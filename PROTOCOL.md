Для RCA 0.4.0 применять [изменения CVBS](docs/CVBS.md). Ниже описана общая версия транспорта с параметрами исходного VGA.

# vgaUSB 1

UART0 USB bridge, 115200 8N1 initially, no CTS. One outstanding request. All multibyte integers little-endian. Wire frame starts and ends with 7e. Escape any 7e or 7d inside (including checksum) as 7d followed by byte XOR 20 hex. Empty frames ignored.

Decoded bytes in order

field | size
---|---
version = 1 | u8
command | u8
sequence | u16
payload length | u16, max 1024
payload | length bytes
CRC-16/CCITT-FALSE | u16, polynomial 1021 hex, seed ffff, no reflection or final xor, header and payload

Reply command 128 ACK / 129 NACK, same sequence. ACK after rendering grants next credit. ASCII response or empty. ARG for invalid command/parameters. Invalid length, version, overflow or CRC discarded, retry after timeout. A fresh delimiter resynchronizes. Host allows four attempts, same sequence. The device caches last valid request sequence and CRC and replays its reply without rendering twice. Start a session with HELLO and random sequence. After reset resend mode and keyframe.

Command decimal | payload and effect
---|---
1 HELLO, 2 CAPS | firmware version, raster and maximum payload
3 STATUS, 4 STATS | ASCII counters before this ACK, scans counts timer wraps, rx includes escaped bytes and delimiters, crc includes malformed frames, overflow counts FIFO events, reset is last boot cause
5 PING | arbitrary data checked and discarded
6 RESET_STATS | clears link and frame counters, retains uptime and scans
7 BAUD | u32 rate, ACK at old rate. Wait 40 ms and send PING at new rate. No valid request within 1300 ms restores 115200
8 CLEAR | fill with terminal background, reset cursor
9 TEXT | ASCII, Russian UTF-8 incl Ёё, CR LF BS DEL. 40×30 cells at 160 MHz
10 CURSOR, 11 COLOR | two bytes, zero-based column and row or foreground and background indices 0..15
12 MODE | u8 format, u16 width 128..320, u16 height 72..240. Clears to black, identity palette, scales to fit 320×240. Required before graphics
13 DITHER | u8 0/2/4/8 threshold or Bayer size, u8 invert 0/1 gray only
14 BRIGHTNESS, 15 CONTRAST | signed byte offset or unsigned Q1.7 gain around 128, gray and RGB
16 PALETTE | 16 bytes mapping COLOR4 indices to physical nibble values
17 BLIT / FRAME_DATA | u16 x,y,w,h then u8 encoding + pixels. Each row byte aligned. Encoding 0 raw, 1 RLE (nonzero u8 count, byte value) across packed bytes. Exact decoded length ≤1024, no clipping
18 BEGIN | marker, empty
19 END / PRESENT | increment frames. Writes visible immediately, no atomic swap
20 HASH | eight hex digits FNV-1a of all 38400 bytes
21 PIXEL | u16 x,y then u8 color
22 LINE, 23 FILL | u16 x0,y0,x1,y1 inclusive then u8 color, unscaled logical coordinates

Format 0 MONO1 MSB first, 1 GRAY8 linear byte, 2 COLOR4 high nibble first, 3 RGB332_COMPAT RRR GGG BB. Physical bits low to high R, G high, B, G low. Internal framebuffer even pixel in low nibble. R and B quantized to 2 levels each, green to 4. Threshold uses nearest code, ordered dithering varies thresholds across pixels. No native 8-bit DAC.


RCA 0.5.0 adds command 26, native MONO1 byte patches within BEGIN/END,
and an experimental 640×288 raster. See docs/CVBS.md for exact format
and capability detection (delta26).

RCA 0.6.0 adds command 27 (compressed native MONO1 skip/literal/repeat)
within BEGIN/END. See docs/CVBS.md. Maximum advertised raster returns
to 512×288; delta26 remains supported.

RCA 0.7.0 advertises 512x576i. MODE 12 accepts 512×576 native MONO1.
In that mode BEGIN/END updates a single buffer, with END synchronized
to the field-pair boundary, not atomic presentation. See docs/CVBS.md.
