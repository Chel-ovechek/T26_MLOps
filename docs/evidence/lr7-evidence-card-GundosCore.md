# Индивидуальная карточка сдачи ЛР7

## Студент и командная версия

- Соловцов Станислав Алексеевич, группа Т.МО41, команда 1, GitHub `GundosCore`.
- ЛР7 «Сервис предсказаний и контракт API». Версия API `0.3.0`. Коммит приёмки в `main` — [`7be03b2`](https://github.com/GundosCore/T26_MLOps/commit/7be03b281176f5a3f881d0ac33499da458df2efa), опубликованный тег — [`lr7-v1`](https://github.com/GundosCore/T26_MLOps/releases/tag/lr7-v1).
- Образ ЛР7 `mlops-flight-delay:lr7-a9ce193`, Image ID `sha256:420f22ef21a9261d1069cf2863b1618edabcabe135d7cb6eb70612708cb5d38a`. Образ собран из `a9ce193`, следующий коммит `2a75486` добавил только HTTP-отчёт. Дерево файлов коммита слияния совпадает с `2a75486`.
- Предыдущая версия — [`lr6-v1`](https://github.com/GundosCore/T26_MLOps/releases/tag/lr6-v1), коммит `f2b320f`. Образ `mlops-flight-delay:lr6-98c7a6f`, Image ID `sha256:9b1c2fff98a9c514b0788ba79bfae11f8e9cf8e9df7019c76fb271d0584901dc`.

## Роль, задача и вклад

В ЛР7 я отвечал за контракт API и интеграцию (Contract owner). В ЛР6 я отвечал за smoke-проверку контейнера и приёмку образа. Личная задача [#97](https://github.com/GundosCore/T26_MLOps/issues/97) закрыта через финальный PR. Критерии задачи: сохранённая OpenAPI совпадает со схемой приложения, smoke-отчёт снят на Compose, Ruff и pytest проходят, тег указывает на коммит с отчётами. Общая задача — [#96](https://github.com/GundosCore/T26_MLOps/issues/96).

- [PR #101](https://github.com/GundosCore/T26_MLOps/pull/101), коммит `5ec7d1a`. Изменения в `src/mlops_team1/api.py`: версия API 0.3.0, ограничения полей `PredictionResponse`, валидация request ID и наблюдаемый отказ запуска при повреждённой модели. [Одобрение Владимира](https://github.com/GundosCore/T26_MLOps/pull/101#pullrequestreview-6004919837).
- [PR #111](https://github.com/GundosCore/T26_MLOps/pull/111), коммиты `a9ce193` и `2a75486`. Принял и интегрировал командные изменения, опубликовал финальный PR со [схемой OpenAPI](../../reports/openapi/lr7-openapi.json), тестом `tests/test_openapi_snapshot.py`, [HTTP-отчётом](../../reports/api/lr7-contract-smoke.json), [таблицей рисков](../api/lr7-risk-table.md) и README. [Одобрение Никиты](https://github.com/GundosCore/T26_MLOps/pull/111#pullrequestreview-6110170425), [зелёный CI](https://github.com/GundosCore/T26_MLOps/actions/runs/46395365807).
- Моё [ревью #107](https://github.com/GundosCore/T26_MLOps/pull/107#pullrequestreview-6096896235) — таблица совместимости API Никиты. Тесты HTTP и OpenAPI подготовил Владимир, экспорт схемы и smoke-скрипт — Екатерина.

## Инженерное решение

Для `X-Request-ID` принимаем до 128 символов из разрешённого набора. Если допустимый идентификатор не передан, сервис выдаёт UUID и возвращает его в заголовке и в JSON предсказания или ошибки. Альтернативой было возвращать любое входное значение. Выбранное правило сохраняет корреляцию для обычных идентификаторов и даёт предсказуемое значение для поиска в логах. Клиентам, которые отправляли пробелы или другие запрещённые символы, нужно использовать идентификатор из ответа.

## Приёмка и диагностика

При приёмке в Compose корректный запрос дал HTTP 200 с `X-Request-ID: lr7-valid`. Для запросов с часом 24, неизвестным полем `actual_delay` и строкой вместо integer получен HTTP 422 с `error_code=validation_error`. Например, `lr7-unknown-field` совпал в заголовке и теле, а `details` указал поле `body.actual_delay` и тип `extra_forbidden`. Контейнер стал healthy, живая схема совпала с сохранённой. Локальный результат Codex: Ruff прошёл, `240 passed, 1 skipped` (DVC).

Мой назначенный контролируемый дефект — убрать декларацию ответа 503 из OpenAPI для `POST /predict`. При таком изменении HTTP 503 без модели продолжит возвращаться, но клиент, читающий схему, потеряет описание `ErrorResponse` для этого статуса. Я воспроизвёл этот сценарий локально. При повторной проверке на копии `lr7-v1` тест `tests/test_openapi_contract.py::test_predict_documents_responses[predict-503]` завершился с кодом 1: в схеме остались только 200 и 422, проверка ожидала также 503. После восстановления декларации тот же тест завершился с кодом 0 (`1 passed`).

## Использование ИИ

Claude помог с планированием работ и первоначальными вариантами контракта. Codex подготовил финальные файлы, сверил их с требованиями и выполнил Ruff, pytest и приёмку в Compose. Организацию работы команды, ревью #107 и слияние PR выполнял я. Результаты автоматизированных запусков указаны с авторством.
