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

## Maximum progressive raster (512×288)

```sh
./RCA-PiP.command --resolution 512x288 --dither-location host
```

The 4:3 window is sampled at 384×288 and centered in a 512×288
frame, with 64 black columns on each side. The original source may
contain less detail than the capture dimensions. The low mode remains
available with --resolution 256x144. Both modes use the same firmware.
For full-raster 16:9 still images use host/vga_image.py --size 512x288.

15-second live test, 2 Mbaud, Bayer4 on Mac: 365 captures, 178 ACKed
changed frames, 11.85 FPS, zero retries, zero CRC and overflow.
First hash 83990d85 matched, SPI clock register 000070c7 (10 MHz),
heap 10656 bytes. Repeated random full framebuffer tests matched at
256×144 and 512×288; gray5 checks also matched. Optical quality not
verified in this run.

512×288 is the maximum native progressive raster in the current driver:
one 512-bit HSPI FIFO per visible line, 288 active lines, final bit black.
A larger raster requires a redesigned multi-burst or interlaced driver.
Two 640×288 1-bit buffers alone would add 9216 bytes to the existing
memory allocation; that leaves very little heap. A 512×576 double
buffer would add 36864 bytes, beyond the available RAM.

## 640×288 experimental wide mode, firmware 0.5.0

```sh
./RCA-PiP.command --resolution 640x288 --dither-location host
```

480×288 samples for a 4:3 window, 80 black columns each side.
The 640 raster is displayed on the same widescreen TV, so pixels
are not assumed square. Adaptive native delta is automatic when the
firmware advertises delta26. Compare with --delta rect; choose
--resolution 512x288 for the previous single-burst mode.

Measured 15 s live: 363 captured, 189 acknowledged (12.57 FPS),
129 patch / 60 rectangle frames, 468942 total TX bytes including
setup/status, no host retransmissions, CRC=0, overflow=0,
first hash 2a16736f matched. Missed counter unchanged at 2 in
the final samples, jitter counter ended at 14. Optical seam,
sharpness and geometry are not measured by these counters.

Identical deterministic 31-frame sparse-change test on real board:
old rectangles 148103 TX bytes / 3.181 s / 9.75 FPS;
adaptive patches 30612 TX bytes / 0.843 s / 36.78 FPS.
Both final hashes a2bac84a, no host retries. This is a sparse
synthetic workload, not live video FPS. Wire saving 79.3%.

## 0.6.0: clean 512×288, higher FPS and Terminal dashboard

640×288 produced a visible black stripe at the SPI refill seam,
as reported by the operator. Reverted to the single-burst 512×288
raster, kept double buffering and added compressed skip/literal/repeat
delta27. Defaults: 512×288, host dithering, 25 FPS cap, 2 Mbaud.
Run:

```sh
./RCA-PiP.command --dashboard
```

Terminal title and a fixed status line show the rolling two-second
rate of acknowledged changed frames and session average, not 50 Hz
scan frequency. Unchanged frames are skipped. Ctrl+C stops playback.

Real live 15-second tests, different video sections (not a paired
codec benchmark): 0.5.0 at 512×288, 25 FPS cap: 245 ACK / 16.33 FPS;
0.6.0 compressed: 336 ACK / 22.31 FPS, 363 captures, 773844 TX bytes,
zero host retries/CRC/overflow. First frame hash a19d54f8 matched.
Scan missed/jitter counters unchanged during compressed live run.
The user reported the stripe on 640; optical verification of the
restored mode and perceived smoothness is pending.

Matched deterministic 40-frame board test including a hash readback
after each frame: adaptive delta26 92159 bytes, 2.413 s, 16.57 FPS;
delta27 97421 bytes, 1.506 s, 26.56 FPS. Both zero host retries and
every frame matched. New format can send slightly more bytes but
needs fewer packets and less encoding/processing time.

## 0.7.0: interlaced high-resolution experiment

```sh
./RCA-PiP.command --resolution 512x576 --dashboard
```

Captures the 4:3 window at 768×576 then resamples horizontally
to 384×576 and adds 64 black columns each side. The logical pixels
are anamorphic on a 16:9 screen; do not assume square pixels.
This does not create source detail absent from the small PiP window.
One SPI transfer per line; 50 fields/s, up to 25 full field pairs/s.
Single framebuffer; moving content can tear. Use the existing
`--resolution 512x288` for the progressive double-buffered mode.

15-second live test: 363 captured, 334 acknowledged, 22.24 FPS,
602600 TX bytes, zero host retries/CRC/overflow. First frame hash
3fe744a9 matched. Missed/jitter counters unchanged across test.
These are transport/ISR measurements, not optical verification.
For a static resolution chart (changes the displayed image):
```sh
PYTHONPATH=host .venv/bin/python tests/interlace.py /dev/cu.usbserial-1110
```
Stop the existing sender first. The chart contains horizontal and
vertical 1–4 pixel lines; thin horizontal lines may flicker.

## Whole macOS desktop (0.7.0 firmware, host update)

```sh
./RCA-Desktop.command
```

This explicitly captures the primary physical display with cursor using
ScreenCaptureKit, scaled to fit a 1024×576 luma canvas and resampled
horizontally to the 512×576i widescreen raster. Aspect ratio is preserved;
the physical macOS display mode is unchanged. No screen images are
stored or uploaded. The live FPS counter remains in Terminal and may
appear on the TV because the entire display is captured.

Stop with Ctrl+C in the sender's Terminal window. The desktop sender
clears the TV on normal exit; --keep-last-frame disables this. To
return to progressive desktop mode use
`./RCA-Desktop.command --resolution 512x288`.
An existing secondary/virtual display can be selected with
`--display-id <CoreGraphics display ID>`; this launcher does not create
or reconfigure displays. PiP remains the default of RCA-PiP.command.

Measured on main display 1, logical 1710×1107, captured at 888×576
within the canvas: 15 s, 351 captured, 327 ACK, 21.76 FPS,
311979 TX bytes, zero retries, no new CRC/overflow events.
Host Bayer/packing 1.82 ms mean; compression + UART + ACK 35.24 ms
mean, 153.05 ms max. At 3 Mbaud retries occurred; also fixed an
independent negative-sleep race. Keep 2 Mbaud default. No virtual
display created: current capture is already scaled, and observed
send/commit latency dominates. Virtual display performance not tested.

## Process-owned virtual macOS display

```sh
./RCA-Virtual.command
```

Creates a separate extended desktop named RCA Virtual Display and captures
only that display, not the physical primary. Requests 512×288 non-HiDPI,
60 Hz; on macOS 26.6.2 (25G83) the system negotiated 256×144 instead.
512×288 was listed but CGDisplaySetDisplayMode returned 1001. The
helper accepts a smaller 16:9 mode and reports the actual geometry;
it rejects a larger or wrong-aspect fallback. Native capture is
nearest-neighbor expanded to the 512×576i output before Bayer, so no
extra source detail is claimed. The main display remains unchanged.
On this Mac the virtual desktop was placed to the left of the main
display. Drag windows across the left edge or use macOS window menu
to move to the named display (if available).

Stop with Ctrl+C in the sender's Terminal. The capture child and
virtual display owner terminate, the display disappears and TV clears.
No startup item, third-party installation, sudo or permission changes.
The helper uses undocumented CoreGraphics CGVirtualDisplay classes
(runtime-checked); macOS updates can break it. See Chromium's
virtual_display_util_mac.mm for API reference:
https://chromium.googlesource.com/chromium/src/+/HEAD/ui/display/mac/test/virtual_display_util_mac.mm

For a more usable square-pixel 16:9 desktop, an explicitly requested
1024×576 mode negotiated at its full size on this Mac:
```sh
./RCA-Virtual.command --virtual-size 1024x576
```
That is horizontally resampled to 512×576i. To select the progressive
output instead, append --resolution 512x288. Only one UART sender
may run at once.

Verified an eight-second bounded capture on actual 256×144: 21 complete
source frames, 7 distinct ACKed updates (mostly static desktop),
first raster hash 011f706c matched, zero retries and CRC/overflow events,
display owner released and only main screen remained. This is not a
motion FPS benchmark. Actual dither/legibility needs optical comparison.

## Local Flask control panel

```sh
./RCA-Control.command
```

Opens Yandex at http://127.0.0.1:18842/ (loopback only).
Optional --autostart starts virtual 512×288 output in RAW changed
rectangles mode. Flask is installed only into the project venv.
The panel exposes source, virtual resolution, output raster,
Bayer size, FPS cap, UART baud and protocol. It lists actual
CoreGraphics online display geometry even if System Settings
does not show the small virtual screen.

RAW modes use existing BLIT 17 with encoding=0: packed MONO1 bytes
are copied into the framebuffer without RLE/DELTA decompression.
RAW changed sends changed rectangles, with a periodic full keyframe;
RAW full sends a complete changed frame. Identical frames are skipped
in both modes. UART framing, CRC and frame commit remain necessary.
At 2 Mbaud a raw 512×288 frame takes at least 92 ms of serial wire
time (18,432 bytes, 8N1), before headers and ACK; 512×576 takes at
least 184 ms. Changed rectangles may be much faster.

Pause stops video and blanks TV while keeping the virtual display.
Apply preserves the same virtual display when its requested size
is unchanged; changing its size or source can remove it.
Stop all removes virtual display and stops sender. Control+C
in the panel's Terminal stops the HTTP server and owned processes.
Closing a browser tab does not stop the panel. Do not start a
second independent RCA sender while the panel is transmitting.

Verified on Mac: page opened in Yandex, virtual display ID 18
256×144, raw-full hash 59ad93b7 and restored raw delta hash
96770813 matched; pause and restart retained ID 18.
Port 18842 was selected because 8765 and 18765 were occupied.
No other service was stopped. Panel uses a per-process request
token and loopback binding, no debug/reloader, no arbitrary shell
commands. No captured images saved. See tests/panel.py.
