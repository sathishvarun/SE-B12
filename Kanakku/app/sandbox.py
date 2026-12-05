"""The Executor's locked room.

Code written by the Coder agent is (1) checked line by line before it runs and
(2) run in a separate Python process with no internet, no file access beyond a
private temp folder, a time limit and a memory limit. Only pandas, numpy and a
few safe standard modules can be used.
"""
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ALLOWED_IMPORTS = {"pandas", "numpy", "math", "statistics", "datetime", "re", "collections", "itertools", "decimal"}
BLOCKED_CALLS = {
    "eval", "exec", "compile", "open", "__import__", "getattr", "setattr", "delattr", "globals", "locals",
    "vars", "input", "breakpoint", "help", "memoryview", "exit", "quit", "dir", "type", "object", "super",
    "classmethod", "staticmethod", "property",
}
SAFE_TO = {"to_dict", "to_list", "to_numpy", "to_frame", "to_period", "to_datetime", "to_timestamp",
           "to_string", "to_timedelta", "to_numeric", "tolist"}
BLOCKED_ATTRS = {"query", "eval", "pipe", "system", "popen", "load", "save", "fromfile", "tofile", "loadtxt",
                 "savetxt", "genfromtxt", "memmap", "ctypeslib", "lib", "io", "f_globals", "f_locals",
                 "gi_frame", "cr_frame", "tb_frame", "style", "plot", "options", "set_option", "api", "testing",
                 "ExcelWriter", "HDFStore", "describe_option", "show_versions"}

TIME_LIMIT = 20          # seconds of CPU
WALL_LIMIT = 30          # seconds on the clock
MEMORY_MB = 1024
OUTPUT_LIMIT = 2_000_000  # bytes of stdout


class CodeRejected(ValueError):
    pass


def check_code(code: str) -> None:
    if len(code) > 20_000:
        raise CodeRejected("code is too long")
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise CodeRejected(f"syntax error on line {e.lineno}: {e.msg}")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] not in ALLOWED_IMPORTS or "." in a.name:
                    raise CodeRejected(f"import of '{a.name}' is not allowed")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in ALLOWED_IMPORTS or node.level:
                raise CodeRejected(f"import from '{node.module}' is not allowed")
            if node.module and "." in node.module:
                raise CodeRejected(f"import from '{node.module}' is not allowed")
        elif isinstance(node, ast.Name):
            if node.id.startswith("__") or node.id in BLOCKED_CALLS:
                raise CodeRejected(f"'{node.id}' is not allowed")
        elif isinstance(node, ast.Attribute):
            a = node.attr
            if a.startswith("_"):
                raise CodeRejected(f"attribute '{a}' is not allowed")
            if a.startswith("read_") or (a.startswith("to_") and a not in SAFE_TO) or a in BLOCKED_ATTRS:
                raise CodeRejected(f"'.{a}' is not allowed (no file, network or eval access)")
        elif isinstance(node, (ast.Global, ast.Nonlocal, ast.AsyncFunctionDef, ast.Await, ast.Yield,
                               ast.YieldFrom, ast.ClassDef, ast.With, ast.AsyncWith, ast.Try)):
            raise CodeRejected(f"'{type(node).__name__}' is not allowed")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            low = node.value.lower()
            if "__" in node.value or "/etc/" in low or "../" in low:
                raise CodeRejected("suspicious text in code")


RUNNER = Path(__file__).with_name("sandbox_runner.py")


def run_code(code: str, data_path: Path) -> dict:
    """Returns {"ok": True, "result": ..., "chart": ...} or {"ok": False, "error": "..."}."""
    try:
        check_code(code)
    except CodeRejected as e:
        return {"ok": False, "error": f"Blocked by safety check: {e}", "blocked": True}

    work = Path(tempfile.mkdtemp(prefix="kk_"))
    try:
        dst = work / ("data" + data_path.suffix)
        shutil.copyfile(data_path, dst)
        (work / "code.py").write_text(code)
        env = {"PATH": "/usr/bin:/bin", "HOME": str(work), "PYTHONHASHSEED": "0",
               "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MPLBACKEND": "Agg",
               "KK_TIME": str(TIME_LIMIT), "KK_MEM": str(MEMORY_MB)}
        if sys.platform == "darwin":
            env["PATH"] = "/usr/bin:/bin:/usr/sbin"
        try:
            p = subprocess.run(
                [sys.executable, "-I", str(RUNNER), str(dst), str(work / "code.py")],
                cwd=work, env=env, capture_output=True, timeout=WALL_LIMIT,
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"The code took longer than {WALL_LIMIT} seconds and was stopped."}
        out = p.stdout[:OUTPUT_LIMIT].decode("utf-8", "replace")
        marker = "\n@@KK_RESULT@@"
        if marker in out:
            payload = out.split(marker, 1)[1]
            try:
                return json.loads(payload)
            except json.JSONDecodeError:
                return {"ok": False, "error": "The result was too large or unreadable."}
        err = p.stderr.decode("utf-8", "replace")[-1500:] or f"process ended with code {p.returncode}"
        if p.returncode < 0 or "MemoryError" in err:
            return {"ok": False, "error": "The code hit the time or memory limit and was stopped."}
        return {"ok": False, "error": err}
    finally:
        shutil.rmtree(work, ignore_errors=True)
