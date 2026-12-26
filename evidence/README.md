# Реальные результаты проверок

- `converter-terminal.png`: четыре вызова CLI AVI → WebM; FFmpeg распознаёт VP9 и полностью декодирует каждый результат, коды завершения 0.
- `terminal-real-screenshot.png`: реальные HTTP-запросы curl к серверу и HTTP-ответы.
- `normcheck-terminal.png`: обе машины Hypothesis проходят; coverage измеряет ветви.
- `mutation-terminal.png`: намеренно изменённый клиент во временной копии; Hypothesis обнаруживает и минимизирует ошибку.
- `coverage-memory.json`, `coverage-sqlite.json`: отдельные измерения, в каждом выполнены тела всех девяти обработчиков.

Изображения — неизменённые снимки окон приложения Terminal macOS, сделанные штатным screencapture.

Повторить положительный прогон: `./run.sh test`.
Повторить мутационный эксперимент: `.venv/bin/python -m examples.check_mutation`.
Эксперимент изменяет только временную копию клиента и ожидает, что Hypothesis найдёт ошибку.
