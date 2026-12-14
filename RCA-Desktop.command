#!/bin/bash
set -eu
cd "$(dirname "$0")"
exec ./RCA-PiP.command --source display --resolution 512x576 --dashboard "$@"
