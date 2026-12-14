#!/bin/bash
set -euo pipefail
source .venv/bin/activate
mkdir -p releases logs
pio run -d firmware | tee logs/build.log
for e in test test80 terminal mono color4 rgb332_compat unified; do
 cp "firmware/.pio/build/$e/firmware.bin" "releases/vga_$e.bin"
done
shasum -a 256 releases/vga_*.bin >releases/SHA256SUMS
