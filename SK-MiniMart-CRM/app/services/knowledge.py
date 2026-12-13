"""Small search engine (BM25) over the help pages in app/knowledge/*.md.

Each file starts with:  audience: public | user | admin   and   lang: en | ta
Public pages answer visitors; 'user' pages need sign-in; 'admin' pages only for Owner/Admin.
Runs with no extra installs. Swap in Qdrant + multilingual-e5 later for larger content (see docs/DATA_AND_MODELS.md).
"""
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"
STOP = set("the a an is are to of and or in on for how do i my we you what can with it this that be by at as from does get please tell me about".split())


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9]+|[஀-௿]+", text.lower())
    out = []
    for w in words:
        if w in STOP or len(w) < 2:
            continue
        if w.isascii() and len(w) > 4:
            for suf in ("ing", "ed", "es", "s", "e"):
                if w.endswith(suf) and len(w) - len(suf) >= 4:
                    w = w[: -len(suf)]
                    break
        out.append(w)
    return out


@lru_cache(maxsize=1)
def load_chunks() -> list[dict]:
    chunks = []
    for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        meta = dict(re.findall(r"^(audience|lang|title):\s*(.+)$", text, re.M))
        body = re.sub(r"^(audience|lang|title):.*$\n?", "", text, flags=re.M)
        for part in re.split(r"\n(?=## )", body):
            part = part.strip()
            if not part:
                continue
            heading = part.splitlines()[0].lstrip("# ").strip()
            chunks.append({"file": path.name, "title": meta.get("title", path.stem), "heading": heading, "text": part,
                           "audience": meta.get("audience", "public").strip(), "lang": meta.get("lang", "en").strip(),
                           "tokens": tokenize(meta.get("title", "") + " " + heading + " " + heading + " " + part)})
    return chunks


def allowed_audiences(user) -> set[str]:
    if user is None:
        return {"public"}
    if user.role in ("owner", "admin"):
        return {"public", "user", "admin"}
    return {"public", "user"}


def search(query: str, user=None, lang: str | None = None, k: int = 3) -> list[dict]:
    chunks = [c for c in load_chunks() if c["audience"] in allowed_audiences(user)]
    if not chunks:
        return []
    q = tokenize(query)
    if not q:
        return []
    n = len(chunks)
    avg = sum(len(c["tokens"]) for c in chunks) / n
    df = Counter()
    for c in chunks:
        df.update(set(c["tokens"]))
    scored = []
    for c in chunks:
        tf = Counter(c["tokens"])
        s = 0.0
        for term in q:
            if term not in tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            s += idf * tf[term] * 2.2 / (tf[term] + 1.2 * (0.25 + 0.75 * len(c["tokens"]) / avg))
        if lang and c["lang"] == lang:
            s *= 1.25
        coverage = len(set(q) & set(tf)) / len(set(q))
        # Most of the question's words must appear, or it isn't really answered here
        if s > 0 and coverage >= (0.5 if len(set(q)) <= 4 else 0.45):
            scored.append((s, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    best = scored[0][0] if scored else 0
    return [dict(c, score=round(s, 2)) for s, c in scored[:k] if s >= max(1.2, best * 0.45)]
