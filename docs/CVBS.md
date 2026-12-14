# Дополнение 0.4.0

Два буфера по 18432 байта, шаг строки 64. Низкое разрешение занимает первые 32 байта каждой из 144 строк. Команда 12 принимает размеры до 512×288. Если ширина больше 256 или высота больше 144, включается большой растр. Вход 384×216 масштабируется. Команда 20 считает хеш только активных байтов. В высоком режиме HSPI работает на 10 МГц (SPI1CLK 0x70c7), 16 слов на строку. Последний бит последнего байта при выводе принудительно чёрный для гашения, то есть 511 управляемых точек из 512, в памяти хранятся все. Строки не дублируются. Синхронизация, период поля и выводы разъёма прежние. Регистры меняются в вертикальном гашении. Шрифт высокого режима использует независимые глифы 16×16, при scale 2 вывод 32×32. Размеры сетки 32×18 или 16×9.

Режим 4 (gray5) принимает GRAY8 256×144. После коррекции на плате каждый пиксель получает 0..4 белые точки в ячейке 2×2. Порядок верхняя левая, нижняя правая, верхняя правая, нижняя левая. Без Bayer выбирается ближайшая ступень, с Bayer порог для соседних ступеней зависит от координат ячейки. Это пространственные полутона при двух уровнях видеосигнала. Временное чередование полей не используется.

## Базовый драйвер

# RCA 0.3.0

Вдохновлено [статьёй EECS](https://eecs.blog/arduino-rca-video-output-to-tv/). Рассмотрен [TVout](https://github.com/Avamander/arduino-tvout/tree/4b9941e3515db16ea5c57203b2bfc8223fbeb96c). В library.properties задана архитектура AVR. Регистры PORT и таймеры AVR отсутствуют на ESP8266. Код TVout не включён в сборку. Сохранены принцип резистивного сложения и монохромная яркость. Мост USB-UART подключён к GPIO1/3, поэтому использование I2S TX на GPIO3 конфликтовало бы с приёмом от компьютера.

Timer1 работает от 80 МГц, делитель 16, 160 отсчётов. Каждые 32 мкс ISR в IRAM принимает решение о следующей половине строки. За период 624 половины, 312 полных строк с частотой 15625 Гц. Номинально 50.080 периода/с. Первые 15 половин содержат 5 коротких, 5 широких и 5 коротких импульсов с отрицательной полярностью. Затем обычный строчный импульс около 4.7 мкс. Активны строки 20..307 включительно. Это экспериментальный PAL-совместимый монохромный 288p, без чересстрочной развёртки, цветовой поднесущей и звука. Работоспособность конкретного телевизора не гарантирована.

Физический буфер 256×144, 4608 байт, MSB first. Каждая строка используется дважды. HSPI выводит 256 пикселей и завершающий чёрный бит со скоростью 5 МГц. Начало примерно через 10.4 мкс, длительность 51.4 мкс, остаток около 2.2 мкс. Во время передачи CPU может принимать UART. Параметры расчётные. Отклонения прерываний проверяются по CCOUNT. С версии 0.3.0 два буфера по 4608 байт. При BEGIN копируем видимую страницу для дельт. END без BEGIN отклоняется. Переключение страницы происходит в Timer1 на границе развёртки, затем передаётся ACK. HASH читает видимую страницу. HELLO, MODE, CLEAR и TEXT отменяют незавершённый кадр.

## Изменения к PROTOCOL.md

- Команды и CRC общие. HELLO начинается с rcaUSB. Команда 25 с байтом 1 или 2 выбирает 32×18 или 16×9 и сбрасывает курсор. Индексы цветов текста и графики конвертируются в чёрный или белый. Рекомендуются 15 на 0.
- MODE ширина 128..256, высота 72..144. В клиенте использовать 128x72, 160x90, 160x120 или 256x144. Сохраняются пропорции внутри 256×144. Для 4:3 телевизора геометрия может требовать настройки формата изображения.
- COLOR4 переводится в яркость по палитре, RGB332 в яркость через LUT 77R+150G+29B с делением на 256. В GRAY8 порог и Bayer выполняет ESP. Для MONO1 без инверсии в родном размере выровненные блоки сразу копируются в экран.
- HASH возвращает FNV-1a от 4608 байт. Команда 24 без данных читает внутренние счётчики. active — запуски HSPI. missed — события занятости на старте следующей строки либо преждевременной готовности в середине строки. Это не число потерянных кадров. jitter1us — отклонение интервала входов ISR от 5120 тактов больше чем на 160 тактов. peakCycles — максимум абсолютного отклонения за весь запуск. Данные не измеряют напряжения и форму сигнала.

## 0.5.0: experimental 640×288, two HSPI bursts per line

No wiring change. Native 640×288 has two 80×288-byte pages, 46080
bytes total. Each visible line is serialized in two 320-bit bursts
through the same 512-bit HSPI FIFO, first at nominal 10.4 us and the
second after the first completes, at 13.333 MHz. The tail ISR waits
at most 8 us for idle. Final bit is black. There is a nonzero refill
gap between bursts; its optical effect must be checked on the TV.
The 50.08 Hz progressive line/field timing is unchanged. Register
clock 00005085. Modes 256×144 and 512×288 remain single-burst.
RAM 79300/81920 bytes (96.8%), measured free heap 1168 bytes.
A further 32 columns in both pages would need 2304 more bytes;
there is no safe reserve with the current architecture. A larger
single page would trade atomic frame presentation for tearing risk.

Alternatives without HSPI: direct GPIO on D7 is technically possible
but the 640 mode allows only about 12 CPU cycles per pixel at 160 MHz,
and software must also poll UART and maintain sync. This approach
has not been bench tested. Arduino ESP8266 core's core_esp8266_i2s.cpp
defines I2SO_DATA as GPIO3, which is tied to the USB-UART bridge TX on
this board. I2S DMA is promising for a redesigned circuit/transport,
not a drop-in replacement on the existing wiring.

## Delta command 26 (native MONO1)

Requires an active BEGIN with a back page, native width and height,
and inversion off. Payload contains one or more records:
u16 little-endian flat packed-byte offset, u8 count 1..255, count
literal replacement bytes. Offset is relative to the active raster
(row-major, no extra stride). Payload <=1024 bytes. All records
validated before mutation. Replacement is idempotent on a retry.
END publishes on the field boundary; ACK confirms base for next
delta. Repeated BEGIN starts again from the visible page.
Host chooses between byte patches and existing RLE rectangles based
on estimated escaped wire bytes plus ACK costs. Every 30th live
frame is a keyframe; unchanged frames are skipped. No lossy delta.

## 0.6.0: single-burst output and compressed delta decoding

Optical feedback on 640×288: black vertical stripe at the two HSPI
bursts' boundary. Default firmware returns to native 512×288, one
continuous SPI burst at 10 MHz per line. The 640 experiment is
retained in Git (1b84c43) and local releases/rca_0.5.0.bin, not
advertised by the 0.6.0 firmware. RAM 69860/81920 bytes; free heap
10608 bytes measured. Command 26 remains available.

Command 27: native MONO1, BEGIN/END, no inversion. Payload starts
with little-endian u16 offset into the packed active raster.
The following tokens are u8 op with high two bits indicating type
and lower six bits encoding count minus one (1..64).
00 skip: preserve bytes; 01 literal: count following bytes;
10 repeat: one following byte repeated count times; 11 invalid.
All tokens and bounds validated before writing. Decoder writes
directly to back page, no extra full-frame buffer; repeat and
literal copies are idempotent on packet retries. Frame is published
at the field boundary. CRC16 uses two nibble lookups per byte.

## 0.7.0: experimental 512×576 interlaced output

MODE 12 accepts native MONO1 512×576; HELLO advertises 512x576i.
The same 36864-byte allocation is used as a single 576-row frame
rather than two progressive 288-row pages. Progressive modes retain
double buffering. The interlaced mode alternates even and odd rows,
625 half-lines per field, nominal 50 fields/s and 25 field pairs/s.
Each line remains one 512-bit HSPI burst at 10 MHz with last bit
forced black. No central refill gap. No claim of certified PAL
compliance or actual TV deinterlacing without optical verification.

Interlaced BEGIN opens an in-place update and END waits for a field
pair boundary. Unlike progressive mode, it is not an atomic page
swap: partially updated imagery can be visible during transmission.
Command 26/27 bounds and packet validation still apply. The mode
supports native MONO1 only. Text and clear use logical row access.

RAM 70444/81920 bytes; free heap 10024 bytes. Repeated switching
between 512×288 and 512×576, 12 random/delta frames, all hashes
matched. One host retry; zero UART CRC/overflow events. Static
test pattern: 154 fields in 3.081 s, 44376 active line transfers,
no growth in missed or jitter counters. TV compatibility, vertical
detail, flicker and tearing require operator observation.
