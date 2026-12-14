#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p logs
/usr/bin/clang -fobjc-arc -O2 -framework Foundation -framework AppKit -framework CoreGraphics host/capture/VirtualDisplay.m -o logs/virtual-display
exec ./RCA-PiP.command --source virtual --virtual-size 512x288 --resolution 512x576 --dashboard "$@"
