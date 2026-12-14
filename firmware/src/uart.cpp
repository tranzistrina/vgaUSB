#ifndef DIAG
#ifdef CVBS
#include "cvbs.h"
#include <user_interface.h>
#else
#include <ESPVGAX2.h>
#include <algorithm>
using V = ESPVGAX2;
constexpr int W = ESPVGAX2_WIDTH, H = 240;
void glyph(int, int, int, int, int);
#endif
static int x, y, fg = 15, bg, lead;
extern volatile uint32_t scans;
static uint32_t errors, overflows, good, frames, rx, dups;
static uint8_t input[1032];
static unsigned used;
static bool escapeByte, drop;
static uint16_t get16(const uint8_t *p) { return p[0] | (p[1] << 8); }
static uint16_t crc(const uint8_t *p, int n) {
  uint16_t c = 65535;
  static const uint16_t table[16] = {0x0000,0x1021,0x2042,0x3063,0x4084,0x50a5,0x60c6,0x70e7,0x8108,0x9129,0xa14a,0xb16b,0xc18c,0xd1ad,0xe1ce,0xf1ef};
  while (n--) {
    c ^= *p++ << 8;
    c = (c << 4) ^ table[c >> 12];
    c = (c << 4) ^ table[c >> 12];
  }
  return c;
}
static void put(uint8_t b) {
  while (((U0S >> 16) & 255) >= 120) {
  }
  U0F = b;
}
static uint8_t reply[220];
static int sizeReply;
static void transmit() {
  put(126);
  for (int i = 0; i < sizeReply; i++) {
    uint8_t b = reply[i];
    if (b == 125 || b == 126) {
      put(125);
      b ^= 32;
    }
    put(b);
  }
  put(126);
}
#ifdef CVBS
int cell = 8;
void resetTextGrid() {
  cell = W >= 512 ? 16 : 8;
  x = y = lead = 0;
}
#else
constexpr int cell = 8;
#endif
static void character(int c) {
  if (lead) {
    int cp = (lead & 31) * 64 + (c & 63);
    lead = 0;
    if ((c & 192) == 128)
      c = cp;
  }
  if (c == 208 || c == 209) {
    lead = c;
    return;
  }
  if (c == 13) {
    x = 0;
    return;
  }
  if (c == 8 || c == 127) {
    if (x)
      x--;
    glyph(x * cell, y * cell, 0, fg, bg);
    return;
  }
  if (c == 10) {
    x = 0;
    y++;
  } else {
    int i = c >= 32 && c <= 126      ? c - 32
            : c >= 1040 && c <= 1103 ? c - 1040 + 95
            : c == 1025              ? 159
            : c == 1105              ? 160
                                     : 31;
    glyph(x * cell, y * cell, i, fg, bg);
    if (++x == W / cell) {
      x = 0;
      y++;
    }
  }
  if (y == H / cell) {
#ifdef CVBS
    memmove(*drawPage, (*drawPage)[cell], (H - cell) * sizeof((*drawPage)[0]));
    memset((*drawPage)[H - cell], fillByte(bg), cell * sizeof((*drawPage)[0]));
#else
    uint8_t *f = (uint8_t *)V::fbb;
    memmove(f, f + 4 * W, 116 * W);
    memset(f + 116 * W, bg * 17, 4 * W);
#endif
    y--;
  }
}
static uint32_t pending, changed;
static bool execute(int cmd, uint8_t *p, int n, char *out) {
#ifdef CVBS
  if (cmd == 25) {
    if (n != 1 || (*p != 1 && *p != 2))
      return false;
    cell = (W >= 512 ? 16 : 8) * (*p);
    x = y = lead = 0;
    cancelFrame();
    return true;
  }
  if (cmd == 1 || cmd == 8 || cmd == 9)
    cancelFrame();
#endif
  switch (cmd) {
  case 1:
  case 2:
#ifdef CVBS
    snprintf(out, 200, "rcaUSB 0.6.0 256x144 %dx288 delta26 delta27 gray5 CVBS PAL50 mono1 gray8 color4-luma rgb332-luma max=1024", MaxW);
    return true;
  case 24:
    snprintf(out, 200,
             "scans=%u active=%u missed=%u jitter1us=%u peakCycles=%u clk=%08x "
             "u=%08x u1=%08x mux=%08x",
             scans, activeLines, missing, late, worst, (unsigned)SPI1CLK,
             (unsigned)SPI1U, (unsigned)SPI1U1, (unsigned)GPMUX);
#else
    snprintf(out, 200, "vgaUSB 0.1.0 %dx240 max=1024", W);
#endif
    return true;
  case 3:
  case 4:
    snprintf(
        out, 200,
        "scans=%u ms=%u cpu=%u heap=%u max=%u frag=%u reset=%u ok=%u crc=%u "
        "overflow=%u rx=%u dup=%u frames=%u xy=%d,%d",
        scans, (unsigned)millis(), ESP.getCpuFreqMHz(), ESP.getFreeHeap(),
        ESP.getMaxFreeBlockSize(), ESP.getHeapFragmentation(),
        ESP.getResetInfoPtr()->reason, good, errors, overflows, rx, dups,
        frames, x, y);
    return true;
  case 5:
    return true;
  case 6:
    errors = overflows = good = rx = dups = frames = 0;
    return true;
  case 7:
    if (n == 4) {
      uint32_t rate;
      memcpy(&rate, p, 4);
      for (unsigned allowed : {115200u, 230400u, 460800u, 921600u, 1000000u,
                               1500000u, 2000000u, 3000000u})
        if (rate == allowed) {
          pending = rate;
          return true;
        }
    }
    return false;
  case 8:
#ifdef CVBS
    memset((*drawPage), fillByte(bg), sizeof((*drawPage)));
#else
    memset((void *)V::fbb, bg * 17, W * 120);
#endif
    x = y = lead = 0;
    return true;
  case 9:
    while (n--)
      character(*p++);
    return true;
  case 10:
    if (n != 2 || p[0] >= W / cell || p[1] >= H / cell)
      return false;
    x = p[0];
    y = p[1];
    return true;
  case 11:
    if (n != 2 || p[0] > 15 || p[1] > 15)
      return false;
    fg = p[0];
    bg = p[1];
    return true;
  default:
#ifdef VIDEO
    extern bool video(int, uint8_t *, int, char *);
    if (cmd == 19 && n == 0) {
#ifdef CVBS
      if (!endFrame())
        return false;
#endif
      frames++;
      return true;
    }
    return video(cmd, p, n, out);
#endif
    return false;
  }
}
static void dispatch() {
  static uint16_t last, check;
  if (used < 8 || input[0] != 1 || get16(input + 4) != used - 8) {
    errors++;
    return;
  }
  uint16_t seq = get16(input + 2), sum = get16(input + used - 2);
  if (crc(input, used - 2) != sum) {
    errors++;
    return;
  }
  if (sizeReply && seq == last && sum == check) {
    dups++;
    transmit();
    return;
  }
  changed = 0;
  last = seq;
  check = sum;
  char *out = (char *)reply + 6;
  *out = 0;
  bool ok = execute(input[1], input + 6, used - 8, out);
  if (ok)
    good++;
  else
    strcpy(out, "ARG");
  reply[0] = 1;
  reply[1] = ok ? 128 : 129;
  reply[2] = seq;
  reply[3] = seq >> 8;
  int n = strlen(out);
  reply[4] = n;
  reply[5] = 0;
  uint16_t c = crc(reply, n + 6);
  reply[n + 6] = c;
  reply[n + 7] = c >> 8;
  sizeReply = n + 8;
  transmit();
  if (pending) {
    while ((U0S >> 16) & 255) {
    }
    delayMicroseconds(250);
    U0D = (80000000u + pending / 2) / pending;
    changed = millis();
    pending = 0;
  }
}
void IRAM_ATTR pollUart() {
  if (changed && millis() - changed > 1300) {
    U0D = 694;
    changed = 0;
    sizeReply = 0;
  }
  if (U0IR & 16) {
    overflows++;
    U0IC = 16;
    drop = true;
  }
  while (U0S & 255) {
    uint8_t b = U0F;
    rx++;
    if (b == 126) {
      if (used && !drop && !escapeByte)
        dispatch();
      used = 0;
      drop = escapeByte = false;
      continue;
    }
    if (drop)
      continue;
    if (escapeByte) {
      b ^= 32;
      escapeByte = false;
    } else if (b == 125) {
      escapeByte = true;
      continue;
    }
    if (used < sizeof(input))
      input[used++] = b;
    else {
      drop = true;
      errors++;
    }
  }
}
#endif
