# ЛР8. Командная приёмка CI и quality gates

Командная задача [#112](https://github.com/GundosCore/T26_MLOps/issues/112). Подготовка CI принята в [#117](https://github.com/GundosCore/T26_MLOps/pull/117). Защита `main` проверена в [#118](https://github.com/GundosCore/T26_MLOps/pull/118). Сборка с выводом Image ID, тесты контракта workflow и инструкция по диагностике вошли через [#124](https://github.com/GundosCore/T26_MLOps/pull/124), [#125](https://github.com/GundosCore/T26_MLOps/pull/125) и [#126](https://github.com/GundosCore/T26_MLOps/pull/126).

## Проверки и артефакты

- Workflow запускается для PR, при push в `main` и вручную. Разрешение токена задано как `contents: read`. Concurrency отменяет устаревшие прогоны одной ветки или PR.
- `quality` последовательно запускает Ruff lint и format, валидацию тестовой CSV, pytest с JUnit, экспорт OpenAPI и smoke training.
- `container` зависит от `quality`. Образ собирается с тегом `mlops-flight-delay:<полный SHA checkout>`. Команда `docker image inspect` выводит Image ID в лог. Образ остаётся на runner.
- В [запуске после интеграции](https://github.com/GundosCore/T26_MLOps/actions/runs/46853301448) на коммите [`7c936c0`](https://github.com/GundosCore/T26_MLOps/commit/7c936c09f557165c16ddc9a577385f4aaeca3c35) оба задания прошли. GitHub сохранил [`ci-reports-46853301448-1`](https://github.com/GundosCore/T26_MLOps/actions/runs/46853301448/artifacts/15590322878). Полный архив по workflow содержит `validation/ci.json`, `tests/ci.xml` и `openapi/ci-openapi.json`. Срок хранения — 14 дней.
- Шаг загрузки работает и после отказа, поэтому красный запуск может содержать только отчёты, успевшие сформироваться. При отказе раньше первого отчёта ZIP может отсутствовать.
- Для `main` обязательны `quality` и `container`. На красном `quality` обычное слияние в #118 было заблокировано. Подробности в [отчёте о защите ветки](lr8-main-rules.md). [Инструкция по диагностике](lr8-diagnostics.md) показывает, как найти первопричину и сопоставить отчёт с запуском.

## Индивидуальные эксперименты

| Участник и задача | Сценарий и первый упавший шаг | Красный run | Зелёный run |
| --- | --- | --- | --- |
| Станислав, [#113](https://github.com/GundosCore/T26_MLOps/issues/113) / [#118](https://github.com/GundosCore/T26_MLOps/pull/118) | `ping()` вернул `lr8-broken`. `Run tests` зафиксировал падение `test_ping`. | [46425501511](https://github.com/GundosCore/T26_MLOps/actions/runs/46425501511) | [46428195966](https://github.com/GundosCore/T26_MLOps/actions/runs/46428195966) |
| Екатерина, [#115](https://github.com/GundosCore/T26_MLOps/issues/115) / [#119](https://github.com/GundosCore/T26_MLOps/pull/119) | `COPY` отсутствующего файла в runtime. `Build immutable image tag` остановил сборку. | [46437738541](https://github.com/GundosCore/T26_MLOps/actions/runs/46437738541) | [46438210892](https://github.com/GundosCore/T26_MLOps/actions/runs/46438210892) |
| Владимир, [#114](https://github.com/GundosCore/T26_MLOps/issues/114) / [#121](https://github.com/GundosCore/T26_MLOps/pull/121) | Сценарий из issue — нарушение форматирования Python, ожидаемый шаг `Check formatting`. | Ссылка на личный отказ пока не подтверждена. | [46596286066](https://github.com/GundosCore/T26_MLOps/actions/runs/46596286066) — успешный CI после правок по ревью #121. |
| Никита, [#116](https://github.com/GundosCore/T26_MLOps/issues/116) / [#122](https://github.com/GundosCore/T26_MLOps/pull/122) | В тестовой CSV числовой `DepHour` заменён на `oops`. `Validate data contract` сообщил нарушение типа. | [46517120087](https://github.com/GundosCore/T26_MLOps/actions/runs/46517120087) | [46518707976](https://github.com/GundosCore/T26_MLOps/actions/runs/46518707976) |

Итоговый SHA командной версии и запуск CI на нём фиксируются при публикации `lr8-v1` в релизе и в [#112](https://github.com/GundosCore/T26_MLOps/issues/112). В личных карточках фиксируются коммиты дефекта и исправления, диагностика и проверенные артефакты.
