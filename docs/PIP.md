# Live PiP from macOS to RCA (4:3)

Requires macOS ScreenCaptureKit, Swift CLI tools, the existing .venv, and
RCA firmware 0.4.0. Open the 4:3 picture-in-picture video in the browser,
then launch from Terminal (which must already have Screen Recording permission):

```sh
./RCA-PiP.command --dither-location host --title "Bad Apple"
./RCA-PiP.command --dither-location esp --title "Bad Apple" --dither 4
```

The title is a substring filter; exactly one small, elevated 4:3 window must
match. The capture uses a desktop-independent window filter, not a monitor,
does not capture audio or the cursor and does not store or upload video.
Closing the window or changing its title ends the capture. Ctrl+C stops it.
Only one sender may use the serial port at a time. Default port is
/dev/cu.usbserial-1110 (CH340); default baud is 2000000.

A 192×144 luma input is centered in the 256×144 RCA raster (32 black columns
on each side). Set the Philips TV to fixed widescreen / 16:9; selecting a
4:3 TV mode would compress this already pillarboxed raster. Physical output
remains 1 bit per pixel. Bayer 2, 4, 8 or threshold (0) produces spatial
gray, not analog gray levels.

- esp (default): transmit GRAY8, perform Bayer on the ESP8266.
- host: compute the same Bayer pattern on Mac, pack a 256×144 MONO1 frame;
  use RLE, deltas and periodic keyframes. This is the fast playback option.
- --fps 15 caps transmission; stale frames are discarded.
- --seconds 12 runs a bounded test. The first frame is verified by comparing
  the board's FNV-1a hash to the expected packed raster. Unchanged frames
  do not need to be sent. Normal exit restores 115200 baud.

## Measured on 14 Dec 2026

macbook-inh, Yandex PiP 192×144, RCA 0.4.0, 2 Mbaud, Bayer 4×4,
12-second runs, changing live video, 15 FPS host limit.

| Location of Bayer | Captured | ACKed changed frames | FPS | Retries | First frame hash |
|---|---:|---:|---:|---:|---|
| ESP8266 | 297 | 36 | 2.93 | 0 | d39c5767 (matched) |
| Mac | 291 | 161 | 13.40 | 0 | 7dda0aaa (matched) |

Both runs ended with zero UART CRC/overflow events and unchanged reset cause.
The test logs stay local under logs/. Frame counts are transport and buffer
verification, not optical measurements. Actual synchronization, picture
quality, cropping and apparent aspect ratio require checking the television.
Screen capture of the Yandex window works from already-authorized Terminal;
the MCP shell does not have Screen Recording access. No macOS permissions were
changed. No firmware changes or reflashing needed.
