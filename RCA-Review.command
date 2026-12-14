#!/bin/bash
cd "$(dirname "$0")" || exit 1
exec .venv/bin/python -u host/visual_test.py /dev/cu.usbserial-1110 --review
