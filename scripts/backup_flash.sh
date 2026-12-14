#!/bin/bash
set -eu
umask 077
port=${1:?port}
mkdir -p backups
test ! -e backups/original.bin
esptool -p "$port" flash-id | tee logs/identity.log
grep -q '68:c6:3a:fc:74:b2' logs/identity.log
grep -q '4MB' logs/identity.log
for i in {0..7}; do
  for speed in 230400 115200; do
    esptool -p "$port" -b "$speed" read-flash $((524288*i)) 524288 backups/part$i && break
  done
  test "$(wc -c <backups/part$i)" -eq 524288
done
cat backups/part[0-7] >backups/original.bin
esptool -p "$port" verify-flash 0 backups/original.bin
shasum -a 256 backups/original.bin >backups/original.sha256
