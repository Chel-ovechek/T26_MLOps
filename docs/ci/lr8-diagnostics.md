# ЛР8. Диагностика красного CI

Автор: Скворцов Никита Дмитриевич, Т.МО41, команда 1, @snikersito. Задача: #116, общий issue #112.

## 1. Найти нужный запуск

1. В PR откройте блок checks, затем Details у упавшего `quality` или `container`.
2. Сверьте: событие (`pull_request`), ветку, HEAD SHA, run ID (число в URL `/actions/runs/<run_id>`). На PR workflow проверяет merge-коммит; SHA проверяемой сборки видно в логе шага Checkout.
3. Откройте первый упавший шаг (красный крестик). Пропущенные шаги после него не причина.
4. Если run отменён как устаревший, он относится к более раннему коммиту ветки; нужен run для текущего HEAD.

## 2. Скачать отчёты

В Summary запуска, раздел Artifacts: ZIP `ci-reports-<run_id>-<attempt>`. Он хранится 14 дней, потом исчезает, поэтому доказательства для карточки скачиваются сразу. Внутри пути от `reports`:

- `validation/ci.json`
- `tests/ci.xml`
- `openapi/ci-openapi.json`

## 3. Что открыть в каждом отчёте

| Файл | Что смотреть |
|---|---|
| `validation/ci.json` | `passed` и массив `checks`: у нарушенной проверки `passed: false` |
| `tests/ci.xml` | число падений (`failures`) и `testcase` с `failure` |
| `openapi/ci-openapi.json` | `info.version` и раздел `paths` |

## 4. Ожидаемый отказ моей проверки

Дефект: в `tests/fixtures/flights_sample_v1.csv` в первой строке данных `DepHour` равен `oops` вместо `5`.

- Упадёт шаг `Validate data contract`, код выхода 1, в логе `FAIL types` с `DepHour` и `oops`.
- `pytest` и `container` не запустятся, потому что идут после упавшего шага и `needs: quality`.
- Отчёт сохранится, так как upload выполняется с `if: always()`: в `validation/ci.json` будет `passed: false` и запись `types` с `passed: false`.
- Исправление: вернуть `5` и повторить валидатор и pytest. Корневая причина: нечисловое значение в колонке с типом число.

## 5. Фактический красный запуск

- Run: https://github.com/GundosCore/T26_MLOps/actions/runs/46517120087 (run ID 46517120087), коммит с дефектом 433d09c.
- Упавший шаг: `Validate data contract`. В логе: `FAIL types: 1 violation(s): DepHour line 2: 'oops'`, затем `Process completed with exit code 1`.
- Шаги `Run tests`, `Export OpenAPI`, `Smoke training` и job `container` пропущены; `Upload diagnostics` выполнен.
- В красном ZIP `ci-reports-46517120087-1` только `validation/ci.json`: `passed: false`, проверка `types` с `passed: false`.