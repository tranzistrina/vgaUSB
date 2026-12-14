# vgaUSB 0.1.0

Внешний экран на Wemos D1 mini (ESP8266EX, 4 MiB) с вводом через USB-UART. Плата формирует развёртку ESPVGAX2, рисует текст и преобразует блоки в 16 физических цветов. **Проверены USB и содержимое памяти. На стенде пока нет VGA-монитора.**

[Статус](VGA_STATUS.md) · [Подключение](hardware/WIRING.md) · [Протокол](PROTOCOL.md) · [Linux](docs/LINUX.md) · [Замеры](benchmarks/matrix.md) · [Драйвер и права](docs/DRIVER.md)

## Запуск на подготовленном Mac

```sh
cd ~/Projects/esp8266-usb-vga
source .venv/bin/activate
P=/dev/cu.usbserial-1110
python host/vga_terminal.py --list-ports
python host/vga_terminal.py --port "$P" --clear --text "Hello VGA! Привет!" --status
python host/vga_terminal.py --port "$P" --cursor 0 3 --color 15 0 --text "ESP8266"
printf 'Line 1\r\nLine 2' | python host/vga_terminal.py --port "$P"
python host/vga_terminal.py --port "$P" --file STATUS.md
python host/vga_terminal.py --port "$P" --interactive
python host/vga_image.py test_images/gradient.png --port "$P" --baud 460800 --mode gray8 --dither bayer4
python host/vga_image.py test_images/bars.png --port "$P" --baud 460800 --mode rgb332-compat
python host/vga_video.py video.mp4 --port "$P" --baud 460800 --mode mono1 --size 128x72 --fps 10
python host/vga_benchmark.py --port "$P" --baud 460800 --seconds 30 --target
```

Выход из интерактивного режима Ctrl+D. При включении unified показывает тест. После сброса скорость 115200. Утилиты согласуют --baud и возвращают базовую скорость при штатном завершении. После аварийного прерывания на другой скорости может потребоваться RESET. Сначала проверить порт, особенно при переподключении. Не открывать несколько клиентов сразу.

Изображения по умолчанию помещаются в 256×144 с полями. --crop для обрезки. --size выбирает входное разрешение из семи протестированных. У GRAY8 доступны --brightness от -128 до 127, --contrast 0..255 (128 без изменения), --invert и --dither threshold/bayer2/bayer4/bayer8. В RGB332_COMPAT без дизеринга используется LUT. В MONO1 картинка уже бинарная. COLOR4 упаковывается на компьютере. Видео требует FFmpeg, хранит только последний полученный кадр, отправляет отличающиеся прямоугольники и ключевой кадр каждые --key 30 подтверждений. --raw отключает RLE и дельты.

## Сборка с чистого checkout

```sh
PYTHON=python3.12 bash scripts/setup.sh
source .venv/bin/activate
bash scripts/build.sh
shasum -c releases/SHA256SUMS
```

Установка требует Git, Python, доступа к PlatformIO и локального шрифта. Под Linux нужен fontconfig. Файл шрифта генерируется локально и может отличаться. Версии и лицензии см. docs/DRIVER.md. Двоичные файлы хранятся на Mac. Для одного профиля заменить ENV на имя из таблицы.

```sh
pio run -d firmware -e ENV
bash scripts/flash.sh "$P" ENV
```

Сценарии прошивки привязаны к проверенной плате. Перед первой записью на стенде выполнен bash scripts/backup_flash.sh "$P". Не повторять поверх сохранённого дампа. Для другого экземпляра сначала идентификация и новая резервная копия. Параметры всех сборок — D1 mini, 4 MiB, размер раздела программы 1044464, распиновка hardware/WIRING.md. Имена releases/vga_ENV.bin, контрольные суммы [SHA256SUMS](releases/SHA256SUMS).

ENV | МГц | статическая RAM, Б | Flash PIO, Б | проверка
---|---:|---:|---:|---
test80 |80|58928|274631|диагностика до переноса ISR, финальный файл собран
test |160|66608|276467|диагностика до переноса ISR, финальный файл собран
terminal |160|68088|280719|ранний вариант прошит, исправления проверены в unified
mono |160|70368|283287|собран, MODE 0/1
color4 |160|70368|283287|собран, MODE 2
rgb332_compat |160|70368|283287|собран, MODE 3
unified |160|70368|283303|прошит, UART и framebuffer проверены

Физический буфер 320×240, 256×240 только у test80. 256×144 занимает 320×180 с полями. Формат изображения и частота сканирования независимы. Не включать RGB332_NATIVE без другой схемы, см. [исследование](hardware/RGB332_RESEARCH.md).
