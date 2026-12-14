#!/bin/bash
set -eu
port=${1:?port}
env=${2:?environment}
image=firmware/.pio/build/$env/firmware.bin
test -f "$image"
shasum -c backups/original.sha256
test "$(wc -c <backups/original.bin)" -eq 4194304
test -z "$(lsof -t "$port" "${port/cu./tty.}" 2>/dev/null || true)"
esptool -p "$port" flash-id >logs/check.log
grep -q 'ESP8266EX' logs/check.log
grep -q '68:c6:3a:fc:74:b2' logs/check.log
grep -q '4MB' logs/check.log
esptool --chip esp8266 -p "$port" -b 230400 write-flash 0 "$image"
