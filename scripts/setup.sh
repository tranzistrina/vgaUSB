#!/bin/bash
set -eu
mkdir -p .refs firmware/lib firmware/include logs releases benchmarks
"${PYTHON:-python3}" -m venv .venv
source .venv/bin/activate
python -m pip install -r host/requirements.txt platformio==6.2.0 esptool==5.6.0
if [ "${1:-}" != rca ]; then
if ! test -d .refs/espvgax2; then
 git clone https://github.com/smaffer/espvgax2 .refs/espvgax2
 git -C .refs/espvgax2 checkout --detach f70aac3e02cb88015be7077fa6debd3e128d0e4f
fi
if ! test -e firmware/lib/ESPVGAX2; then
 ln -s ../../.refs/espvgax2 firmware/lib/ESPVGAX2
fi
python scripts/driver.py
fi
font=/System/Library/Fonts/Menlo.ttc
if [ ! -f "$font" ]; then font=$(fc-match -f '%{file}' 'DejaVu Sans Mono'); fi
python scripts/font.py "$font" >firmware/include/font.h
