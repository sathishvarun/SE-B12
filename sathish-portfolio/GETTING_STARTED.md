# Getting started on your Mac (from the very first step)

## 1. Put the folder in place
Unzip `sathish-portfolio.zip` into `~/Downloads/SE-B12/`. You'll have `~/Downloads/SE-B12/sathish-portfolio`.

## 2. Just look at it
Double-click `dist/index.html`. That single file is the whole website.

## 3. Open the project in VS Code
VS Code → **File → Open Folder…** → `sathish-portfolio` → **Terminal → New Terminal**.

## 4. Create and activate the virtual environment (for tests)
```bash
cd ~/Downloads/SE-B12/sathish-portfolio
python3 -m venv .venv
source .venv/bin/activate
pip install pytest playwright pillow
python -m playwright install chromium
```
There are no API keys, passwords or `.env` file. The page needs none.

## 5. Change text and rebuild
1. Edit `src/data.js` (career, projects, skills, articles, FAQ, phone, email).
2. Run:
```bash
./start.sh
```
3. Open http://localhost:8600.

## 6. Run the tests (all must pass)
```bash
pytest -q
```
Screenshots of every section on desktop, iPhone and Android: `tests/screens/`.
