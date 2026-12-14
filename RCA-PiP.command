#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p logs
/usr/bin/swiftc -parse-as-library -O host/capture/PiP.swift -o logs/pip
exec .venv/bin/python -u host/capture/pip_stream.py "$@"
