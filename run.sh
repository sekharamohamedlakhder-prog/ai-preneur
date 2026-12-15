#!/usr/bin/env sh
# Cash Assistant - start on this computer (macOS / Linux): sh run.sh
set -e
cd "$(dirname "$0")"
PY=python3; command -v $PY >/dev/null 2>&1 || PY=python
[ -x .venv/bin/python ] || { echo "[1/4] Creating the Python environment..."; $PY -m venv .venv; }
VPY=.venv/bin/python
echo "[2/4] Installing packages (first time only takes a minute)..."
if [ -d wheels ]; then $VPY -m pip install -q --no-index --find-links wheels -r requirements.txt
else $VPY -m pip install -q -r requirements.txt; fi
echo "[3/4] Preparing the database and the made-up demo shops..."
$VPY manage.py migrate -v 0
$VPY manage.py load_demo
echo "[4/4] Starting: http://127.0.0.1:8000   (Ctrl+C to stop)   Demo login: demo / demo1234"
( sleep 3; (command -v xdg-open >/dev/null && xdg-open http://127.0.0.1:8000) || (command -v open >/dev/null && open http://127.0.0.1:8000) || true ) >/dev/null 2>&1 &
exec $VPY manage.py runserver 127.0.0.1:8000 --insecure
