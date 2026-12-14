#include "cvbs.h"
#include "font.h"
#include <ESP8266WiFi.h>
#include <SPI.h>
static_assert(F_CPU == 160000000L, "timings require 160MHz");
alignas(4) static Page pages[2];
Page *volatile frontPage = &pages[0];
Page *drawPage = &pages[0];
static Page *volatile pending = nullptr;
void cancelFrame() { drawPage = frontPage; }
void beginFrame() {
  Page *src = frontPage;
  drawPage = src == &pages[0] ? &pages[1] : &pages[0];
  memcpy(drawPage, src, sizeof(Page));
}
bool endFrame() {
  if (drawPage == frontPage)
    return false;
  asm volatile("memw" ::: "memory");
  pending = drawPage;
  while (pending) {
  } // Timer1 publishes at the next field boundary, before ACK.
  return true;
}
volatile uint32_t scans, late, activeLines, missing, worst;
static uint16_t halfLine;
static uint32_t last;
static inline __attribute__((always_inline)) uint32_t cycles() {
  uint32_t now;
  asm volatile("rsr %0, ccount" : "=a"(now));
  return now;
}
static inline __attribute__((always_inline)) void untilCycle(uint32_t start,
                                                             uint32_t ticks) {
  while (uint32_t(cycles() - start) < ticks) {
  }
}
// 624 half-lines per progressive field. HSPI shifts independently during the
// second half.
static void IRAM_ATTR pulse() {
  const uint32_t start = cycles();
  const int n = halfLine;
  if (++halfLine == 624) {
    halfLine = 0;
    if (pending) {
      frontPage = pending;
      pending = nullptr;
    }
    scans++;
  }
  if (last) {
    uint32_t gap = start - last;
    uint32_t delta = gap > 5120 ? gap - 5120 : 5120 - gap;
    if (delta > worst)
      worst = delta;
    if (delta > 160)
      late++;
  }
  last = start;
  if (n < 15) {
    GPOC = 1 << 5;
    uint32_t t = cycles();
    untilCycle(t, (n >= 5 && n < 10) ? 4352 : 368);
    GPOS = 1 << 5;
    return;
  }
  if (n & 1) {
    if (n >= 41 && n < 617 && !(SPI1CMD & SPIBUSY))
      missing++;
    return;
  }
  GPOC = 1 << 5;
  uint32_t edge = cycles();
  const bool visible = n >= 40 && n < 616;
  bool busy = SPI1CMD & SPIBUSY;
  if (visible && !busy) {
    const uint32_t *row = (const uint32_t *)(*frontPage)[(n - 40) >> 2];
    volatile uint32_t *fifo = &SPI1W0;
    for (int k = 0; k < 8; k++)
      fifo[k] = row[k];
    fifo[8] = 0;
  }
  untilCycle(edge, 744);
  GPOS = 1 << 5;
  if (visible) {
    if (busy) {
      missing++;
      return;
    }
    untilCycle(edge, 1664);
    SPI1CMD = SPIBUSY;
    activeLines++;
  }
}
void startCVBS() {
  pinMode(D1, OUTPUT);
  digitalWrite(D1, HIGH);
  SPI.begin();
  SPI.setFrequency(5000000);
  SPI.setBitOrder(MSBFIRST);
  GPMUX &= ~(1 << 9);
  SPI1CLK = (15 << 12) | (7 << 6) | 15;
  SPI1C = 0;
  SPI1C1 = 0;
  SPI1U = SPIUMOSI;
  SPI1U1 = 256u << SPILMOSI; // MSB first, 256 pixels followed by one black bit
  SPI1W0 = 0;
  SPI1CMD = SPIBUSY;
  delayMicroseconds(60);
  timer1_disable();
  timer1_isr_init();
  timer1_attachInterrupt(pulse);
  timer1_enable(TIM_DIV16, TIM_EDGE, TIM_LOOP);
  timer1_write(160);
}
void glyph(int x, int y, int index, int fg, int bg) {
  extern int cell;
  const int scale = cell / 8;
  for (int j = 0; j < 8; j++) {
    uint8_t row = pgm_read_byte(&glyphs[index][j]);
    for (int i = 0; i < 8; i++)
      for (int dy = 0; dy < scale; dy++)
        for (int dx = 0; dx < scale; dx++)
          dot(x + i * scale + dx, y + j * scale + dy,
              fillByte((row >> i) & 1 ? fg : bg));
  }
}
static void label(int y, const char *s) {
  int x = 16;
  while (*s) {
    glyph(x, y, *s++ - 32, 15, 0);
    x += 8;
  }
}
void setup() {
  WiFi.persistent(false);
  WiFi.mode(WIFI_OFF);
  Serial.begin(115200);
  Serial.setDebugOutput(false);
  U0IE = 0;
  for (int y = 0; y < H; y++)
    for (int x = 0; x < W; x++) {
      bool frame = x == 0 || x == 255 || y == 0 || y == 143;
      bool bars = y >= 52 && y < 80 && ((x / 16) & 1);
      bool grid = y >= 84 && y < 108 && (((x / 8) ^ (y / 8)) & 1);
      bool ramp = y >= 112 && y < 128 && (((x % 4) * 4 + y % 4) * 16 < x);
      dot(x, y, frame || bars || grid || ramp);
    }
  label(12, "ESP8266 RCA READY");
  label(26, "256x144 CVBS 50Hz v0.3");
  startCVBS();
}
void pollUart();
void loop() {
  uint32_t t = millis();
  for (;;) {
    for (int i = 0; i < 4096; i++)
      pollUart();
    if (millis() - t > 250) {
      ESP.wdtFeed();
      t = millis();
    }
  }
}
