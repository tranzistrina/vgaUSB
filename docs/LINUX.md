# Linux

Python 3.10+ и FFmpeg в PATH. Для клиента достаточно

```sh
git clone https://github.com/tranzistrina/vgaUSB.git
cd vgaUSB
python3 -m venv .venv
. .venv/bin/activate
pip install -r host/requirements.txt
python host/vga_terminal.py --list-ports
ls -l /dev/serial/by-id/ /dev/ttyUSB* /dev/ttyACM*
```

Выберите именно мост платы, проверьте владельца через stat и группы через id. На Debian/Ubuntu администратор может добавить пользователя в dialout командой usermod -aG dialout USER, на Arch обычно uucp. Перезайти в сессию. Не запускать клиента от root. Если USB-адаптер не имеет серийного номера, by-id может отсутствовать.

```sh
P=/dev/ttyUSB0
python host/vga_terminal.py --port "$P" --text 'Привет' --status
python host/vga_video.py :desktop --port "$P" --baud 460800 --mode mono1 --fps 10
```

:desktop захватывает X11 через Pillow ImageGrab. Для отдельной сессии можно запустить Xvfb :92 -screen 0 640x360x24, приложение и отправитель с DISPLAY=:92. Xvfb сам по себе не расширяет текущий рабочий стол. Для расширения X11 нужны поддержка виртуального выхода драйвером и выбор области захвата. На Wayland следующий шаг — разрешение ScreenCast portal и поток PipeWire. VKMS создаёт отдельный DRM/KMS-выход, потребуется поддержка композитора. Модули ядра и настройки системы не менялись.

Источник → Pillow/FFmpeg → pack → сравнение блоков/RLE → Link → ESP8266 → VGA. Для RP2040/RP2350 сохранить wire-протокол и заменить прошивку. Захват X11 на целевом компьютере и реальные Linux-драйверы USB требуют проверки.
