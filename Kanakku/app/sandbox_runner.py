"""Runs inside a separate, limited Python process. Never imported by the web app."""
import builtins
import json
import math
import os
import sys


def _limits():
    try:
        import resource
        t = int(os.environ.get("KK_TIME", "20"))
        m = int(os.environ.get("KK_MEM", "1024")) * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_CPU, (t, t))
        resource.setrlimit(resource.RLIMIT_FSIZE, (5_000_000, 5_000_000))
        if sys.platform.startswith("linux"):
            resource.setrlimit(resource.RLIMIT_AS, (m, m))
    except Exception:
        pass


def _emit(obj):
    sys.stdout.write("\n@@KK_RESULT@@" + json.dumps(obj, ensure_ascii=False, default=str))
    sys.stdout.flush()


def main():
    data_path, code_path = sys.argv[1], sys.argv[2]
    code = open(code_path, encoding="utf-8").read()
    _limits()

    import numpy as np
    import pandas as pd

    if data_path.endswith(".csv"):
        df = None
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                df = pd.read_csv(data_path, encoding=enc, low_memory=False)
                break
            except UnicodeDecodeError:
                continue
    else:
        df = pd.read_excel(data_path, engine="openpyxl")
    os.remove(data_path)
    os.remove(code_path)

    # Cut the network: any socket use now fails.
    import socket

    def _no_net(*a, **k):
        raise PermissionError("network access is disabled")
    socket.socket = _no_net  # type: ignore
    socket.create_connection = _no_net  # type: ignore
    socket.getaddrinfo = _no_net  # type: ignore

    allowed = {"pandas", "numpy", "math", "statistics", "datetime", "re", "collections", "itertools", "decimal"}
    real_import = builtins.__import__

    def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name.split(".")[0] not in allowed or level:
            raise ImportError(f"import of '{name}' is not allowed")
        return real_import(name, globals, locals, fromlist, level)

    safe_names = ["abs", "all", "any", "bool", "dict", "divmod", "enumerate", "filter", "float", "format",
                  "frozenset", "int", "isinstance", "len", "list", "map", "max", "min", "print", "range",
                  "reversed", "round", "set", "slice", "sorted", "str", "sum", "tuple", "zip", "ValueError",
                  "KeyError", "TypeError", "Exception", "ZeroDivisionError", "IndexError", "True", "False", "None"]
    safe_builtins = {n: getattr(builtins, n) for n in safe_names if hasattr(builtins, n)}
    safe_builtins["__import__"] = safe_import
    g = {"__builtins__": safe_builtins, "pd": pd, "np": np, "math": math, "df": df}

    try:
        exec(compile(code, "<agent-code>", "exec"), g)
    except Exception as e:  # report the error back to the Reviewer/Coder loop
        _emit({"ok": False, "error": f"{type(e).__name__}: {str(e)[:600]}"})
        return

    if "result" not in g:
        _emit({"ok": False, "error": "The code did not set a variable called `result`."})
        return
    _emit({"ok": True, "result": to_jsonable(g["result"], pd, np), "chart": clean_chart(g.get("chart"))})


def to_jsonable(r, pd, np):
    def scalar(v):
        if isinstance(v, (np.integer,)):
            return int(v)
        if isinstance(v, (np.floating, float)):
            return None if (isinstance(v, float) and math.isnan(v)) or np.isnan(v) else round(float(v), 4)
        if isinstance(v, (pd.Timestamp,)):
            return v.isoformat()
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return None
        if isinstance(v, (int, str, bool)):
            return v
        return str(v)

    if isinstance(r, pd.Series):
        r = r.reset_index()
        r.columns = [str(c) for c in r.columns]
    if isinstance(r, pd.DataFrame):
        total = int(r.shape[0])
        r = r.head(500)
        if not isinstance(r.index, pd.RangeIndex):
            r = r.reset_index()
        rows = [[scalar(v) for v in row] for row in r.itertuples(index=False, name=None)]
        return {"kind": "table", "columns": [str(c) for c in r.columns], "rows": rows, "total_rows": total}
    if isinstance(r, dict):
        return {"kind": "table", "columns": ["item", "value"],
                "rows": [[str(k), scalar(v)] for k, v in list(r.items())[:500]], "total_rows": len(r)}
    if isinstance(r, (list, tuple)):
        return {"kind": "table", "columns": ["value"], "rows": [[scalar(v)] for v in list(r)[:500]],
                "total_rows": len(r)}
    return {"kind": "value", "value": scalar(r)}


def clean_chart(c):
    if not isinstance(c, dict):
        return None
    try:
        labels = [str(x)[:40] for x in list(c.get("labels", []))[:30]]
        values = [float(x) for x in list(c.get("values", []))[:30]]
        if not labels or len(labels) != len(values):
            return None
        return {"type": "bar", "title": str(c.get("title", ""))[:80], "labels": labels, "values": values}
    except Exception:
        return None


if __name__ == "__main__":
    main()
