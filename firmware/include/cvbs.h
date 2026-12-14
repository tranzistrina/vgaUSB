#pragma once
#include <Arduino.h>
#ifndef CVBS_MAX_W
#define CVBS_MAX_W 512
#endif
constexpr int MaxW = CVBS_MAX_W, MaxH = 288;
extern int W, H;
void selectRaster(int width, bool interlace = false);
bool frameOpen();
uint8_t *drawRow(int y);
const uint8_t *visibleRow(int y);
void clearDraw(uint8_t value);
void resetTextGrid();
extern volatile uint32_t scans, late, activeLines, missing, worst;
using Page = uint8_t[MaxH][MaxW / 8];
extern Page *drawPage;
extern Page *volatile frontPage;
void beginFrame();
bool endFrame();
void cancelFrame();

void startCVBS();
void glyph(int, int, int, int, int);
inline int luminance(int c) {
  return 76 * (c & 1) + 50 * (c & 2) + 29 * ((c >> 2) & 1) +
         50 * ((c >> 3) & 1);
}
inline void dot(int x, int y, bool on) {
  auto &v = drawRow(y)[x >> 3];
  uint8_t mask = 128 >> (x & 7);
  if (on)
    v |= mask;
  else
    v &= ~mask;
}
inline uint8_t fillByte(int c) { return luminance(c) >= 128 ? 255 : 0; }
