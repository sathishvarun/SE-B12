"""Upload checks, reading CSV/Excel safely, and masking personal details before anything goes to the AI."""
import io
import re
import secrets
import zipfile
from pathlib import Path

import pandas as pd

from . import config

ALLOWED = {".csv": "csv", ".xlsx": "xlsx"}
ZIP_RATIO_LIMIT = 100          # unpacked size may be at most 100x the upload
ZIP_UNPACKED_LIMIT = 200 * 1024 * 1024


class UploadError(ValueError):
    pass


def safe_display_name(name: str) -> str:
    name = Path(name or "file").name
    name = re.sub(r"[^\w.\- ()]", "_", name)[:120]
    return name or "file"


def check_and_store(raw: bytes, orig_name: str, max_mb: int, max_rows: int) -> dict:
    if not raw:
        raise UploadError("The file is empty.")
    if len(raw) > max_mb * 1024 * 1024:
        raise UploadError(f"The file is larger than {max_mb} MB.")
    ext = Path(orig_name or "").suffix.lower()
    if ext not in ALLOWED:
        raise UploadError("Only .csv and .xlsx files are accepted (Excel files with macros are not).")
    kind = ALLOWED[ext]

    if kind == "xlsx":
        if raw[:4] != b"PK\x03\x04":
            raise UploadError("This doesn't look like a real Excel file.")
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                names = z.namelist()
                total = sum(i.file_size for i in z.infolist())
                if total > ZIP_UNPACKED_LIMIT or total > len(raw) * ZIP_RATIO_LIMIT:
                    raise UploadError("This Excel file unpacks to an unsafe size.")
                if any(n.lower().endswith("vbaproject.bin") for n in names):
                    raise UploadError("Excel files with macros are not accepted.")
                if "xl/workbook.xml" not in names:
                    raise UploadError("This doesn't look like a real Excel file.")
        except zipfile.BadZipFile:
            raise UploadError("This Excel file is damaged.")
    else:
        head = raw[:4096]
        if b"\x00" in head:
            raise UploadError("This doesn't look like a text CSV file.")

    df = read_frame_bytes(raw, kind)
    if df.shape[1] == 0 or df.shape[0] == 0:
        raise UploadError("No rows found. Check the first row has column names.")
    if df.shape[0] > max_rows:
        raise UploadError(f"The file has more than {max_rows:,} rows.")
    if df.shape[1] > 200:
        raise UploadError("The file has more than 200 columns.")

    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = secrets.token_hex(16) + "." + kind
    (config.UPLOAD_DIR / stored).write_bytes(raw)
    return {
        "stored_name": stored,
        "size": len(raw),
        "n_rows": int(df.shape[0]),
        "n_cols": int(df.shape[1]),
        "columns": describe_columns(df),
    }


def read_frame_bytes(raw: bytes, kind: str) -> pd.DataFrame:
    try:
        if kind == "csv":
            for enc in ("utf-8-sig", "cp1252", "latin-1"):
                try:
                    return pd.read_csv(io.BytesIO(raw), encoding=enc, low_memory=False)
                except UnicodeDecodeError:
                    continue
            raise UploadError("Couldn't read the text in this CSV.")
        return pd.read_excel(io.BytesIO(raw), engine="openpyxl")
    except UploadError:
        raise
    except Exception:
        raise UploadError("Couldn't read this file. Save it again as CSV or .xlsx and retry.")


def read_stored(stored_name: str) -> pd.DataFrame:
    p = config.UPLOAD_DIR / Path(stored_name).name
    return read_frame_bytes(p.read_bytes(), p.suffix.lstrip("."))


def describe_columns(df: pd.DataFrame) -> list[dict]:
    out = []
    for c in df.columns[:200]:
        s = df[c]
        kind = "number" if pd.api.types.is_numeric_dtype(s) else "text"
        if kind == "text":
            sample = s.dropna().astype(str).head(20)
            if len(sample) and sample.str.match(r"^\d{4}-\d{2}-\d{2}").mean() > 0.8:
                kind = "date"
        out.append({"name": str(c)[:80], "type": kind, "empty": int(s.isna().sum())})
    return out


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
LONGNUM_RE = re.compile(r"(?<!\d)\d{11,}(?!\d)")


def mask_value(v) -> str:
    s = str(v)
    s = EMAIL_RE.sub("[email]", s)
    s = PHONE_RE.sub("[phone]", s)
    s = LONGNUM_RE.sub("[number]", s)
    return s[:60]


def masked_sample(df: pd.DataFrame, n: int = 5) -> list[dict]:
    rows = df.head(n).to_dict(orient="records")
    return [{str(k)[:80]: mask_value(v) for k, v in r.items()} for r in rows]


def preview(df: pd.DataFrame, n: int = 20) -> dict:
    head = df.head(n).astype(object).where(df.head(n).notna(), "")
    return {"columns": [str(c) for c in df.columns], "rows": head.astype(str).values.tolist()}


def excel_safe(v):
    """Stop formula injection: a cell starting with = + - @ is stored as text."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v
