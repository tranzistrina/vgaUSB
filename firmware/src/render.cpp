#ifdef VIDEO
#include <ESPVGAX2.h>
#include <algorithm>
namespace {
using V = ESPVGAX2;
int mode = -1, width = 256, height = 144, scaleW = 320, scaleH = 180;
int bright = 0, contrast = 128, dither = 0, invert = 0;
uint16_t xpos[321];
uint8_t ypos[241];
uint8_t ranks[64], lut[256], palette[16], scratch[1024];
int read16(const uint8_t *p) { return p[0] + 256 * p[1]; }
int level(int a) {
  return std::clamp(((a - 128) * contrast) / 128 + 128 + bright, 0, 255);
}
int quant(int c, int steps, int t) { return (level(c) * steps + t) / 255; }
int rgb(int v, int t) {
  int r = quant((v >> 5) * 255 / 7, 1, t),
      g = quant(((v >> 2) & 7) * 255 / 7, 3, t), b = quant((v & 3) * 85, 1, t);
  return r | ((g & 1) << 3) | (g & 2) | (b << 2);
}
void refresh() {
  for (int i = 0; i < 256; i++)
    lut[i] = rgb(i, 127);
  for (int y = 0; y < 8; y++)
    for (int x = 0; x < 8; x++) {
      int v = 0;
      for (int k = 1; k < dither; k *= 2)
        v = 4 * v + 2 * !!((x ^ y) & k) + !!(y & k);
      ranks[y * 8 + x] =
          dither ? (2 * v + 1) * 255 / (2 * dither * dither) : 127;
    }
}
int color(int v, int x, int y) {
  int t = ranks[(y & 7) * 8 + (x & 7)];
  switch (mode) {
  case 0:
    return v ? 15 : 0;
  case 1:
    return (int(level(v) > t) ^ invert) * 15;
  case 2:
    return palette[v];
  default:
    return dither ? rgb(v, t) : lut[v];
  }
}
void pixel(int x, int y, int c) {
  if (x < 0 || y < 0 || x >= width || y >= height)
    return;
  int left = (320 - scaleW) / 2, top = (240 - scaleH) / 2;
  for (int j = y * scaleH / height; j < (y + 1) * scaleH / height; j++)
    for (int i = x * scaleW / width; i < (x + 1) * scaleW / width; i++)
      V::putpixel(i + left, j + top, c);
}
bool blit(uint8_t *p, int n) {
  if (n < 9)
    return false;
  int x = read16(p), y = read16(p + 2), w = read16(p + 4), h = read16(p + 6),
      enc = p[8];
  if (!w || !h || x + w > width || y + h > height || enc > 1)
    return false;
  int ppb = mode == 0   ? 8
            : mode == 2 ? 2
                        : 1,
      stride = (w + ppb - 1) / ppb, len = stride * h;
  if (len > 1024)
    return false;
  p += 9;
  n -= 9;
  if (enc) {
    int count = 0;
    if (n % 2)
      return false;
    for (int i = 0; i < n; i += 2) {
      if (!p[i] || count + p[i] > len)
        return false;
      memset(scratch + count, p[i + 1], p[i]);
      count += p[i];
    }
    if (count != len)
      return false;
    p = scratch;
  } else if (n != len)
    return false;
  // Prepare one packed output row. Preserve adjacent nibbles on partial
  // updates.
  for (int j = 0; j < h; j++) {
    const uint8_t *src = p + j * stride;
    int start = xpos[x], stop = xpos[x + w], dest = ypos[y + j];
    auto row = (uint8_t *)V::fbb + 160 * dest;
    int col = start;
    for (int i = 0; i < w; i++) {
      int v = mode == 0   ? ((src[i >> 3] >> (7 - (i & 7))) & 1)
              : mode == 2 ? ((src[i >> 1] >> (4 - 4 * (i & 1))) & 15)
                          : src[i];
      int c = color(v, x + i, y + j);
      int limit = xpos[x + i + 1];
      while (col < limit) {
        auto &cell = row[col >> 1];
        cell = (col & 1) ? ((cell & 15) | (c << 4)) : ((cell & 240) | c);
        col++;
      }
    }
    for (int k = dest + 1; k < ypos[y + j + 1]; k++) {
      auto dst = (uint8_t *)V::fbb + 160 * k;
      int first = (start + 1) / 2;
      if (start & 1)
        dst[start / 2] = (dst[start / 2] & 15) | (row[start / 2] & 240);
      if (stop & 1)
        dst[stop / 2] = (dst[stop / 2] & 240) | (row[stop / 2] & 15);
      memcpy(dst + first, row + first, stop / 2 - first);
    }
  }
  return true;
}
} // namespace
bool video(int cmd, uint8_t *p, int n, char *out) {
  if (mode < 0 && cmd != 12 && cmd != 20)
    return false;
  switch (cmd) {
  case 12: {
    if (n != 5 || p[0] > 3)
      return false;
#ifdef ONLY_MONO
    if (p[0] > 1)
      return false;
#endif
#ifdef ONLY_COLOR
    if (p[0] != 2)
      return false;
#endif
#ifdef ONLY_RGB
    if (p[0] != 3)
      return false;
#endif
    int w = read16(p + 1), h = read16(p + 3);
    if (w < 128 || h < 72 || w > 320 || h > 240)
      return false;
    width = w;
    height = h;
    mode = *p;
    scaleW = std::min(320, w * 240 / h);
    scaleH = std::min(240, h * 320 / w);
    for (int i = 0; i <= w; i++)
      xpos[i] = (320 - scaleW) / 2 + i * scaleW / w;
    for (int j = 0; j <= h; j++)
      ypos[j] = (240 - scaleH) / 2 + j * scaleH / h;
    for (int i = 0; i < 16; i++)
      palette[i] = i;
    refresh();
    memset((void *)V::fbb, 0, 38400);
    return true;
  }
  case 13:
    if (n != 2 || (*p != 0 && *p != 2 && *p != 4 && *p != 8) || p[1] > 1)
      return false;
    dither = *p;
    invert = p[1];
    refresh();
    return true;
  case 14:
    if (n != 1)
      return false;
    bright = int8_t(*p);
    refresh();
    return true;
  case 15:
    if (n != 1)
      return false;
    contrast = *p;
    refresh();
    return true;
  case 16:
    if (n != 16)
      return false;
    for (int i = 0; i < 16; i++)
      if (p[i] > 15)
        return false;
    memcpy(palette, p, 16);
    return true;
  case 17:
    return blit(p, n);
  case 18:
    return !n;
  case 20: {
    uint32_t hash = 2166136261u;
    for (int i = 0; i < 38400; i++)
      hash = (hash ^ V::fbb[i]) * 16777619u;
    sprintf(out, "%08x", hash);
    return true;
  }
  case 21:
  case 22:
  case 23: {
    if (n != (cmd == 21 ? 5 : 9) || p[n - 1] > 15)
      return false;
    int x = read16(p), y = read16(p + 2), c = p[n - 1];
    if (x >= width || y >= height)
      return false;
    if (cmd == 21) {
      pixel(x, y, c);
      return true;
    }
    int a = read16(p + 4), b = read16(p + 6);
    if (a >= width || b >= height)
      return false;
    if (cmd == 23) {
      for (int j = y; j <= b; j++)
        for (int i = x; i <= a; i++)
          pixel(i, j, c);
      return true;
    }
    int dx = abs(a - x), dy = -abs(b - y), err = dx + dy;
    for (;;) {
      pixel(x, y, c);
      if (x == a && y == b)
        break;
      int e = 2 * err;
      if (e >= dy) {
        err += dy;
        x += x < a ? 1 : -1;
      }
      if (e <= dx) {
        err += dx;
        y += y < b ? 1 : -1;
      }
    }
    return true;
  }
  default:
    return false;
  }
}
#endif
