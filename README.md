# RCA USB display · ESP8266 · 0.4.0

Активный вариант — **чёрно-белый композитный выход CVBS через жёлтый RCA**. Плата формирует синхронизацию, выводит изображение и принимает текст, картинки и видео по тому же USB. Поддержка VGA приостановлена, прежняя документация в [VGA.md](VGA.md).

[Подключение с номиналами](hardware/RCA.md) · [Результаты](STATUS.md) · [Тайминги](docs/CVBS.md) · [Протокол](PROTOCOL.md) · [Linux](docs/LINUX.md)

На Mac и ESP уже установлено. Для запуска нужен обычный телевизор с VIDEO IN 75 Ом. При отключённом питании соединить D1 через 576 Ом и D7 через 249 Ом с центром RCA, GND с обоймой. Замену 560 и 240 Ом см. в схеме. Не соединять GPIO напрямую. Выбрать AV PAL или Auto. Телевизор Philips принял сигнал. Для сравнения геометрии, крупного текста и движения запустить RCA-Review.command на Mac.

## Высокое разрешение и полутона

На Philips оставить режим «Широкий экран». Запустить RCA-HiRes.command для шести ручных проверок. Используются те же D1 и D7. Для теста 0.4 нужна свежая версия сгенерированного font.h. При обновлении старого checkout выполнить PYTHON=python3.12 bash scripts/setup.sh rca перед сборкой.

После активации .venv и задания P как ниже

```sh
python host/rca.py terminal --port "$P" --size 512x288 --scale 2 --text 'Привет!'
python host/rca.py image test_images/gradient.png --port "$P" --baud 2000000 --mode gray5 --dither bayer4
python host/rca.py video video.mp4 --port "$P" --size 512x288 --mode mono1 --fps 5 --baud 2000000
python host/rca.py terminal --port "$P" --size 256x144 --scale 1 --clear
```

Выбор разрешения очищает экран. У gray5 вход строго 256×144, физический буфер 512×288. Пять градаций создаются пространственно на ESP. Телевизор может сглаживать мелкие точки или показывать узор. Реальная различимость зависит от полосы пропускания тракта. Сравнение скоростей и границ проверки в STATUS.md.

## Команды на Mac

```sh
cd /Users/inh/Projects/esp8266-usb-vga
source .venv/bin/activate
P=/dev/cu.usbserial-1110
python host/rca.py terminal --list-ports
python host/rca.py status --port "$P"
python host/rca.py terminal --port "$P" --clear --text 'Привет, телевизор!' --status
python host/rca.py terminal --port "$P" --interactive
printf 'One\r\nTwo' | python host/rca.py terminal --port "$P"
python host/rca.py image test_images/gradient.png --port "$P" --mode gray8 --dither bayer4 --baud 460800
python host/rca.py image test_images/bars.png --port "$P" --mode rgb332-compat --dither bayer8 --baud 460800
python host/rca.py video video.mp4 --port "$P" --mode mono1 --fps 10 --baud 1000000
python host/rca.py benchmark --port "$P" --mode mono1 --baud 1000000 --seconds 30
```

По RESET возвращается тестовая картинка. Ctrl+D завершает интерактивный режим. Терминал 32×18, поддерживает --cursor X Y, --color 15 0, --file FILE. Для видео требуется FFmpeg. В Linux заменить порт и пользоваться тем же клиентом, для X11 источник :desktop. Размеры --size до 512x288 включительно. По умолчанию letterbox, есть --crop. Видеоклиент передаёт изменения, применяет RLE и периодические ключевые кадры. --raw принудительно отправляет полные кадры. Форматы gray8, color4 и rgb332-compat на выходе монохромные. Для фотографий рекомендуется gray8 с Bayer, для скорости mono1.

## Сборка

В чистой копии проекта установить зависимости командой PYTHON=python3.12 bash scripts/setup.sh rca. На настроенном Mac достаточно

```sh
source .venv/bin/activate
bash scripts/build_rca.sh
shasum -c releases/RCA_SHA256SUMS
```

Сборка PlatformIO espressif8266 4.2.1 / Arduino 3.1.2 / d1_mini / 160 МГц. Для записи на идентифицированную плату с проверенным исходным дампом предусмотрена bash scripts/flash.sh "$P" rca. Переустановка для подключения RCA не нужна. Файл releases/rca_unified.bin хранится на Mac. Шрифт генерируется локально, поэтому на другой системе возможна другая контрольная сумма. Полный дамп в Git не включён.

## Проверка 0.3.0

В 0.3.0 полные видеокадры переключаются на границе развёртки. [Измерено 16.70 FPS при 2 Мбод](benchmarks/rca03.md). Для крупного текста использовать python host/rca.py terminal --port "$P" --scale 2 --clear --text 'Привет!' и --scale 1 для возврата.

## Скорости предыдущей версии 0.2.0 на Mac

В 30-секундных прогонах полных MONO1 256×144 без сжатия получены [7.43 FPS](benchmarks/rca-long.md) при 460800, [13.68 FPS](benchmarks/rca-1m.md) при 1000000 и [19.50 FPS](benchmarks/rca-2m-long.md) при 2000000. Тест видео на 2 Мбод дал 225/225 подтверждений при 14.94 FPS. Для повтора

```sh
ffmpeg -f lavfi -i "testsrc2=size=256x144:rate=15:duration=15" -pix_fmt yuv420p test15.mp4
python host/rca.py video test15.mp4 --port "$P" --mode mono1 --raw --fps 15 --baud 2000000
```

[UART](benchmarks/rca-uart.md) · [Четыре входных формата](benchmarks/rca-2m.md). Это скорость завершения команд на ESP. Электрический сигнал и отображение телевизором пока не измерены.
