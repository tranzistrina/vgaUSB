#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p logs
url=http://127.0.0.1:18842
if /usr/sbin/lsof -nP -iTCP:18842 -sTCP:LISTEN >/dev/null 2>&1; then
    if /usr/bin/curl -fsS --max-time 2 "$url/api/health" | grep -q '"service":"rca-control"'; then
        /usr/bin/open -a Yandex "$url/"
        exit 0
    fi
    echo "Port 18842 is used by another service"; exit 1
fi
.venv/bin/python -c 'import flask' 2>/dev/null || .venv/bin/python -m pip install -r host/panel/requirements.txt
/usr/bin/clang -fobjc-arc -O2 -framework Foundation -framework AppKit -framework CoreGraphics host/capture/VirtualDisplay.m -o logs/virtual-display
/usr/bin/swiftc -parse-as-library -O host/capture/PiP.swift -o logs/pip
(for i in $(seq 1 20); do
  if /usr/bin/curl -fsS --max-time 1 "$url/api/health" 2>/dev/null | grep -q '"service":"rca-control"'; then
    /usr/bin/open -a Yandex "$url/"; exit 0
  fi
  sleep 0.5
done) &
exec .venv/bin/python -u host/panel/app.py "$@"
