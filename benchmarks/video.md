# Видеотесты с реальным USB, 460800, MONO1

Контент | вход | передано / всего | FPS по ACK | пропуск | повторы
---|---|---:|---:|---:|---:
Движущийся квадрат, старый цикл ожидания |256×144 10 fps|34/60|5.61|26|0
Квадрат, события готовности, ключ каждые 60 |256×144 12 fps|358/360|11.93|2|0
testsrc2, полные блоки, повтор после исправлений клиента |128×72 10 fps|100/100|9.93|0|0

Для квадрата счётчик END вырос с 354 до 712, rx с 3674301 до 3695945 включая команды, crc и overflow без изменений. Преимущество дельт зависит от содержимого. Предыдущий прогон testsrc2 прервался после 46 кадров, см. STATUS.md.

```sh
ffmpeg -f lavfi -i "color=black:s=256x144:r=12:d=30" -vf "drawbox=x=0:y=50:w=8:h=8:color=white:t=fill,scroll=h=0.01" -pix_fmt yuv420p motion30.mp4
python host/vga_video.py motion30.mp4 --port "$P" --baud 460800 --fps 12 --mode mono1 --key 60
ffmpeg -f lavfi -i "testsrc2=size=256x144:rate=10:duration=10" -pix_fmt yuv420p detail.mp4
python host/vga_video.py detail.mp4 --size 128x72 --port "$P" --mode mono1 --baud 460800 --fps 10 --raw
``` 
