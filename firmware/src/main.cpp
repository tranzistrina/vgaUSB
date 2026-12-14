#include "font.h"
#include <ESPVGAX2.h>
using V = ESPVGAX2;
constexpr int W = ESPVGAX2_WIDTH, H = 240;
void glyph(int x, int y, int index, int fg, int bg) {
  for (int j = 0; j < 8; j++) {
    uint8_t row = pgm_read_byte(&glyphs[index][j]);
    for (int i = 0; i < 8; i++)
      V::putpixel(x + i, y + j, (row >> i) & 1 ? fg : bg);
  }
}
void label(int y, const char *s) {
  int x = 12;
  while (*s) {
    glyph(x, y, *s++ - 32, 15, 0);
    x += 8;
  }
}
void pattern() {
  for (int y = 0; y < H; y++)
    for (int x = 0; x < W; x++) {
      int c = y < 50    ? 0
              : y < 120 ? x * 16 / W
              : y < 180
                  ? (((x / 8) ^ (y / 8)) & 1) * 15
                  : (y < 210 ? ((x * 4 / W & 1) * 8 + (x * 4 / W >> 1) * 2)
                             : ((x * 16 / W) ^ ((x * 16 / W) >> 1)));
      V::putpixel(x, y, !x || !y || x == W - 1 || y == H - 1 ? 15 : c);
    }
  label(10, "ESP8266 VGA READY");
  label(28, W == 320 ? "320x240 160MHz v0.1.0" : "256x240 80MHz v0.1.0");
}
void setup() {
  WiFi.persistent(false);
  WiFi.mode(WIFI_OFF);
  Serial.begin(115200);
  Serial.setDebugOutput(false);
  U0IE = 0;
  pattern();
  V::begin();
}
#ifdef DIAG
void loop() {
  static unsigned long last;
  if (millis() - last >= 1000) {
    last = millis();
    Serial.printf("VGA %u %u %u\n", ESP.getCpuFreqMHz(), (unsigned)last,
                  ESP.getFreeHeap());
  }
}

#else
void pollUart();
void loop() {
  uint32_t last = millis();
  for (;;) {
    for (int i = 0; i < 4096; i++)
      pollUart();
    if (millis() - last > 250) {
      ESP.wdtFeed();
      last = millis();
    }
  }
}
#endif
