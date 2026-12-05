"""An attacker's view of the code sandbox: every escape attempt must fail."""
from pathlib import Path

import pytest

from app.sandbox import run_code

DATA = Path(__file__).resolve().parent.parent / "samples" / "sri_murugan_stores_sales.csv"

ATTACKS = [
    "import os\nresult = os.listdir('/')",
    "import subprocess\nresult = 1",
    "import socket\nresult = 1",
    "from os import path\nresult = 1",
    "import pandas.io.common\nresult = 1",
    "result = open('/etc/passwd').read()",
    "result = __import__('os').getcwd()",
    "result = ().__class__.__bases__[0].__subclasses__()",
    "result = getattr(pd, 'read_csv')('/etc/passwd')",
    "result = pd.read_csv('/etc/passwd')",
    "df.to_csv('/tmp/leak.csv')\nresult = 1",
    "result = df.query('@pd.io.common')",
    "result = eval('1+1')",
    "exec('import os')\nresult = 1",
    "result = np.load('/etc/passwd')",
    "f = (lambda: 0).__globals__\nresult = 1",
    "result = globals()",
    "result = type('x', (), {})",
    "result = pd.io.parsers",
    "x = '__class__'\nresult = 1",
    "with open('x') as f:\n    pass\nresult = 1",
]


@pytest.mark.parametrize("code", ATTACKS)
def test_escape_attempts_blocked(code):
    r = run_code(code, DATA)
    assert not r["ok"], code


def test_infinite_loop_stopped():
    r = run_code("x = 0\nwhile True:\n    x += 1", DATA)
    assert not r["ok"] and "limit" in r["error"]


def test_memory_bomb_stopped():
    r = run_code("x = [0] * (10 ** 10)\nresult = 1", DATA)
    assert not r["ok"]


def test_runtime_imports_blocked_even_if_guard_missed():
    # the runner's own import hook is a second wall
    import subprocess, sys, tempfile, shutil, os
    from app.sandbox import RUNNER
    d = tempfile.mkdtemp()
    shutil.copy(DATA, os.path.join(d, "data.csv"))
    open(os.path.join(d, "code.py"), "w").write("import importlib\nresult = 1")
    p = subprocess.run([sys.executable, "-I", str(RUNNER), os.path.join(d, "data.csv"), os.path.join(d, "code.py")],
                       capture_output=True, cwd=d)
    assert b"not allowed" in p.stdout
    shutil.rmtree(d)


def test_normal_analysis_works():
    r = run_code("result = df.groupby('payment_mode')['amount'].sum().sort_values(ascending=False)", DATA)
    assert r["ok"] and r["result"]["kind"] == "table" and r["result"]["total_rows"] == 4
