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

## Запуск в PyCharm

Откройте корневую папку проекта и создайте интерпретатор Python 3.13
в `.venv`. После установки зависимостей выполните `./run.sh server`.
Приложение доступно на `http://127.0.0.1:9012`, схема OpenAPI доступна
по адресу `/docs`.

API ждёт завершения конвертации, запущенной через `subprocess`.
По умолчанию используется файл `practice.sqlite`. Переменная
`DATABASE_PATH` задаёт путь к другому файлу. В режиме `TEST_MODE=1`
вызов FFmpeg заменяется функцией, которая возвращает входную строку.

```python
import base64
from pathlib import Path
from src.client import APIClient

api = APIClient()
try:
    api.api_store_entity(1, ip="127.0.0.1", locale="ru", platform="macOS")
    data = base64.b64encode(Path("samples/1-red.avi").read_bytes()).decode()
    api.api_store_instruction(1, data, entity=1, tags="video")
    reply = api.api_retrieve_reply(1)
    if reply["stage"] == "done":
        Path("samples/result.webm").write_bytes(base64.b64decode(reply["response"]))
    else:
        print(reply["error"])
finally:
    api.close()
```

Команда `./run.sh test` запускает две машины состояний Hypothesis.
Обе проходят все девять обработчиков через HTTP-клиент. Первая работает
с моделью в памяти, вторая — с временной SQLite через PonyORM.
Команда печатает отчёт о покрытии ветвей после прогона.

## HTTP API

Передавайте `Accept: application/json` и `Accept-Language: en`.
Для PUT нужен `Content-Type: application/json`. Сервер проверяет
`Content-Type`, `Accept` и `Accept-Language` в этом порядке. Первый
неподходящий заголовок определяет ответ 415 или 406.
Повторный PUT с тем же ID возвращает существующую запись.

| Метод и маршрут | Входные данные |
| --- | --- |
| PUT `/api/store-entity/{id}` | Query: `ip`, `locale`, `platform` |
| GET `/api/show-entity` | Необязательный фильтр `locale` |
| GET `/api/retrieve-entity` | Query: `id` |
| PUT `/api/store-instruction/{id}` | Query: `entity`, необязательные `description`, `tags`. Видео как строка Base64 в query-параметре `argument`; дополнительно сервер принимает JSON-строку |
| GET `/api/show-instruction/{entity}` | Необязательный фильтр `stage` |
| GET `/api/retrieve-instruction` | Query: `id` |
| GET `/api/show-reply/{instruction}` | Необязательный фильтр `stage` |
| GET `/api/retrieve-reply` | Query: `id` (совпадает с ID задачи) |
| GET `/api/show-report` | Уникальные пары `locale, tags` для Entity за последние восемь минут. Если подходящей инструкции нет, `tags` равно `null` |

`APIClient` предоставляет методы с именами маршрутов, например
`api_store_entity` и `api_retrieve_reply`. Методы добавляют заголовки,
возвращают разобранный JSON и возбуждают `httpx.HTTPStatusError` при
ошибке HTTP. Поле `response` содержит WebM в Base64 при статусе `done`.
При статусе `error` объяснение находится в поле `error`.
Максимальный размер входного AVI — 16 МиБ.

## Проверка после нормоконтроля

Модель в `tests/test_http_model.py` содержит 11 правил `@rule` и два
инварианта. Для каждой из девяти операций API определено отдельное правило.
Ожидаемые поля строятся из входных данных в словарях независимо от ответа
сервера; временные поля проверяются по интервалу выполнения запроса.
После каждого шага проверяются состояние и отчёт. Проверяются повторные
идентификаторы, фильтры, отсутствующие записи/связи, пустой аргумент и заголовки.

Для отдельного измерения покрытия каждой реализации:

```bash
COVERAGE_FILE=.coverage.memory .venv/bin/python -m coverage run --branch --source=src -m pytest tests/test_http_model.py::TestHTTP -q
COVERAGE_FILE=.coverage.memory .venv/bin/python -m coverage report
COVERAGE_FILE=.coverage.sqlite .venv/bin/python -m coverage run --branch --source=src -m pytest tests/test_http_model.py::TestSQLiteHTTP -q
COVERAGE_FILE=.coverage.sqlite .venv/bin/python -m coverage report
```

Проверка 26.12.2026: обе машины проходят; все девять обработчиков выполнены
в каждом отдельном измерении. Покрытие `src/api.py` с учётом ветвей — 97%,
клиента — 100%, SQLite-слоя — 98%. Общие 100% не заявляются: MBT использует
тестовый преобразователь, а CLI проверяется отдельно на настоящих AVI.
Результаты измерений и снимки настоящего Terminal находятся в `evidence/`.
Временная мутация `api_show_report → []` обнаружена Hypothesis; рабочий
клиент этой мутации не содержит.

Для воспроизведения намеренной ошибки: `.venv/bin/python -m examples.check_mutation`.
