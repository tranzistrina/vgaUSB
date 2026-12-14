#!/bin/bash
set -euo pipefail
source .venv/bin/activate
mkdir -p logs releases
pio run -d firmware -e rca | tee logs/rca-build.log
cp firmware/.pio/build/rca/firmware.bin releases/rca_unified.bin
shasum -a 256 releases/rca_unified.bin > releases/RCA_SHA256SUMS
