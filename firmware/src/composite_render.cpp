#ifdef VIDEO
#include "cvbs.h"
#include <algorithm>
namespace {

int mode = -1, width = 256, height = 144, scaleW = 256, scaleH = 144;
int bright = 0, contrast = 128, dither = 0, invert = 0;
uint16_t xpos[MaxW + 1];
uint16_t ypos[MaxH + 1];
uint8_t ranks[64], lut[256], palette[16], scratch[1024];
int read16(const uint8_t *p) { return p[0] + 256 * p[1]; }
int level(int a) {
  return std::clamp(((a - 128) * contrast) / 128 + 128 + bright, 0, 255);
}
void refresh() {
  for (int i = 0; i < 256; i++) {
    int r = (i >> 5) * 255 / 7, g = (i >> 2 & 7) * 255 / 7, b = (i & 3) * 85;
    lut[i] = (77 * r + 150 * g + 29 * b + 128) >> 8;
  }
  for (int y = 0; y < 8; y++)
    for (int x = 0; x < 8; x++) {
      int v = 0;
      for (int k = 1; k < dither; k *= 2)
        v = 4 * v + 2 * !!((x ^ y) & k) + !!(y & k);
      ranks[y * 8 + x] =
          dither ? (2 * v + 1) * 255 / (2 * dither * dither) : 127;
    }
}
void pixel(int x, int y, int c) {
  if (x < 0 || y < 0 || x >= width || y >= height)
    return;
  for (int j = ypos[y]; j < ypos[y + 1]; j++)
    for (int i = xpos[x]; i < xpos[x + 1]; i++)
      dot(i, j, fillByte(c));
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
  if (mode == 0 && width == W && height == H && !(x % 8) && !(w % 8) &&
      !invert) {
    for (int j = 0; j < h; j++)
      memcpy(&(*drawPage)[y + j][x / 8], p + j * stride, stride);
    return true;
  }
  for (int j = 0; j < h; j++)
    for (int i = 0; i < w; i++) {
      int v = p[j * stride + i / ppb];
      if (mode == 0)
        v = ((v >> (7 - i % 8)) & 1) * 255;
      else if (mode == 2)
        v = luminance(palette[(v >> (4 - 4 * (i & 1))) & 15]);
      else if (mode == 3)
        v = lut[v];
      int t = ranks[((y + j) & 7) * 8 + ((x + i) & 7)];
      if (mode == 4) {
        // 0..4 lit subpixels per 2x2 cell. Bayer controls fractional levels.
        const int gray = level(v);
        const int lit = (4 * (invert ? 255 - gray : gray) + t) / 255;
        const int u = 2 * (x + i), r = 2 * (y + j);
        dot(u, r, lit >= 1);
        dot(u + 1, r + 1, lit >= 2);
        dot(u + 1, r, lit >= 3);
        dot(u, r + 1, lit == 4);
      } else
        pixel(x + i, y + j, ((level(v) > t) ^ invert) ? 15 : 0);
    }
  return true;
}
} // namespace
bool video(int cmd, uint8_t *p, int n, char *out) {
  if (mode < 0 && cmd != 12 && cmd != 20)
    return false;
  switch (cmd) {
  case 12: {
    if (n != 5 || p[0] > 4)
      return false;
    int w = read16(p + 1), h = read16(p + 3);
    if (w < 128 || h < 72 || w > MaxW || h > MaxH ||
        (p[0] == 4 && (w != 256 || h != 144)))
      return false;
    cancelFrame();
    selectRaster(w > 512 ? MaxW : (w > 256 || h > 144 || p[0] == 4) ? 512 : 256);
    width = w;
    height = h;
    mode = *p;
    scaleW = std::min(W, w * H / h);
    scaleH = std::min(H, h * W / w);
    for (int i = 0; i <= w; i++)
      xpos[i] = (W - scaleW) / 2 + i * scaleW / w;
    for (int j = 0; j <= h; j++)
      ypos[j] = (H - scaleH) / 2 + j * scaleH / h;
    for (int i = 0; i < 16; i++)
      palette[i] = i;
    refresh();
    memset((*drawPage), 0, sizeof((*drawPage)));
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
  case 26: {
    if (mode != 0 || width != W || height != H || invert ||
        drawPage == frontPage || !n) return false;
    const unsigned stride=W/8, total=stride*H;
    // Records: LE offset, u8 count, count literal bytes.
    for (int pass=0; pass<2; ++pass) {
      int pos=0;
      while (pos<n) {
        if (n-pos<3) return false;
        unsigned offset=read16(p+pos), count=p[pos+2]; pos+=3;
        if (!count || count>unsigned(n-pos) || offset+count>total) return false;
        if (pass) {
          while (count) {
            unsigned row=offset/stride, col=offset%stride;
            unsigned chunk=std::min(count,stride-col);
            memcpy((*drawPage)[row]+col,p+pos,chunk);
            offset+=chunk; pos+=chunk; count-=chunk;
          }
        } else pos+=count;
      }
    }
    return true;
  }
  case 27: {
    // Compressed replacement stream: skip, literal, repeat. No XOR writes,
    // so retransmitting a packet cannot invert data a second time.
    if (mode != 0 || width != W || height != H || invert ||
        drawPage == frontPage || n < 3) return false;
    const unsigned stride=W/8, total=stride*H;
    for (int pass=0; pass<2; ++pass) {
      unsigned offset=read16(p); int pos=2;
      while (pos<n) {
        unsigned op=p[pos++], count=(op&63)+1, kind=op>>6;
        if (kind==3 || offset+count>total ||
            (kind==1 && count>unsigned(n-pos)) ||
            (kind==2 && pos>=n)) return false;
        if (pass && kind) {
          unsigned left=count, at=offset, src=pos;
          while (left) {
            unsigned row=at/stride,col=at%stride;
            unsigned chunk=std::min(left,stride-col);
            if (kind==1) memcpy((*drawPage)[row]+col,p+src,chunk);
            else memset((*drawPage)[row]+col,p[pos],chunk);
            at+=chunk; src+=chunk; left-=chunk;
          }
        }
        offset+=count;
        if (kind==1) pos+=count;
        else if (kind==2) pos++;
      }
    }
    return true;
  }
  case 18:
    if (n)
      return false;
    beginFrame();
    return true;
  case 20: {
    uint32_t hash = 2166136261u;
    for (int j = 0; j < H; j++)
      for (int i = 0; i < W / 8; i++)
        hash = (hash ^ (*frontPage)[j][i]) * 16777619u;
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
