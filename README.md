# Практическая работа № 2 · Вариант № 2

Веб-приложение преобразует видео AVI в WebM. Утилита использует FFmpeg
и записывает бинарный WebM в стандартный вывод. Сообщения об ошибках
направляются в stderr.

```sh
python -m pip install -r requirements.txt
python -m examples.generate
for file in samples/*.avi; do
  python -m src.convert "$file" > "${file%.avi}.webm"
done
```
