# Карточка ЛР8

- Студент: Скворцов Никита Дмитриевич, группа Т.МО41, команда 1, GitHub @snikersito.
- Лабораторная: ЛР8, Непрерывная интеграция и quality gates. Тег `lr8-v1` указывает на коммит `1a2b3aae5aa6a1cbc9759f0e8aaa71be14fefd39`.
- Роль: автор инструкции по диагностике CI. В ЛР7 я описывал совместимость API (`docs/api/lr7-compatibility.md`), в ЛР8 описываю, как найти причину красного CI по запуску и отчётам.
- Задача: #116 (общий issue #112).
- Личный артефакт: `docs/ci/lr8-diagnostics.md`.
- PR: https://github.com/GundosCore/T26_MLOps/pull/122 (ветка `docs/issue-116-lr8-diagnostics` в `skvortsov`), слит 2 декабря 2026, итог в `skvortsov` — коммит `1f67755d1ee19756e1a0dbf535eaff4a4c0511fb`. Одобрения поставили Владимир (@Chel-ovechek) и Екатерина (@ekaterinagolowatenko).

## Контролируемый отказ

- Дефект: в `tests/fixtures/flights_sample_v1.csv` первая строка данных `2026-01-05,5,0,4` заменена на `2026-01-05,oops,0,4`. Коммит `433d09c6c187cafc51a0769b31793f0301bd2206`.
- Заранее выбранный шаг и сигнал записаны в разделе 4 `docs/ci/lr8-diagnostics.md`, который лежит в коммите `096e3e1`, созданном до коммита с дефектом: упадёт `Validate data contract`, в логе `FAIL types` с `DepHour` и `oops`, код выхода 1, `pytest` и `container` не запустятся.
- Красный run: https://github.com/GundosCore/T26_MLOps/actions/runs/46517120087, run ID 46517120087, событие `pull_request`, коммит с дефектом `433d09c`.
- Фактическая диагностика: упал шаг `Validate data contract`; в логе `FAIL types: 1 violation(s): DepHour line 2: 'oops'` и `Process completed with exit code 1`. `Run tests`, `Export OpenAPI`, `Smoke training` и job `container` пропущены. `Upload diagnostics` выполнился.
- Артефакт красного run: `ci-reports-46517120087-1`, SHA-256 `832ed06a9a075bf39d8dfdf7f5e0c1020848f9ae86c8f362f88bdb8765389e84`. Внутри только `validation/ci.json`: `passed: false`, проверка `types` с `passed: false` и `details: "1 violation(s): DepHour line 2: 'oops'"`, остальные девять проверок `passed: true`. Файлов `tests/ci.xml` и `openapi/ci-openapi.json` в красном ZIP нет, потому что шаги `Run tests` и `Export OpenAPI` не выполнялись.
- Причина: в колонке `DepHour`, которая по контракту числовая, стояло нечисловое значение `oops`.
- Локально до запуска в CI воспроизвёл то же `FAIL types` и код 1 командой `python -m mlops_team1.validate_data --data tests/fixtures/flights_sample_v1.csv --contract data/contract.json --report reports/validation/ci.json`.
- Почему отчёт сохранился: шаг `Upload diagnostics` выполняется с `if: always()`. Почему следующие gates пропущены: шаги после упавшего не выполняются, а `container` зависит от `quality` через `needs`.

## Исправление и зелёный run

- Отдельный коммит `73cafb1e94dd6256a1d8e384078cc3c372dbbad2`: `fix: восстановить числовой DepHour в fixture (ЛР8)`. Файл вернулся к состоянию из main, в итоговом diff PR CSV отсутствует (Files changed: один файл).
- Зелёный run: https://github.com/GundosCore/T26_MLOps/actions/runs/46518707976, run ID 46518707976, коммит исправления `73cafb1`. `quality` и `container` success.
- Артефакт `ci-reports-46518707976-1`, SHA-256 `d578006e7749eec46fcf07232794207e01cee5834aca0a4b010a71a6e1b97f96`, срок хранения 14 дней. Файлы в ZIP (проверил список имён): `validation/ci.json`, `tests/ci.xml`, `openapi/ci-openapi.json`.
- В описании PR оба run сопоставлены с коммитами.

## Локальные проверки до коммитов

`ruff check` без замечаний, `ruff format --check` без замечаний (79 файлов), `pytest` 241 passed.

## Инженерное решение и риск

- Решение: быстрая проверка контракта данных стоит раньше pytest, поэтому дефект данных виден за секунды и не тратит время на дорогие шаги; отчёт при этом сохраняется благодаря `if: always()`.
- Риск: артефакт хранится 14 дней и потом исчезает. Мера: скачал красный и зелёный ZIP сразу и записал их SHA-256 и run ID в эту карточку.
- Замечание ревьюера про `tests/ci.xml` в документе проверил по `ci.yml` на базовом коммите `ef65162`: шаг `Run tests` пишет `reports/tests/ci.xml`, шаг `Upload diagnostics` загружает три пути, поэтому документ соответствует конфигурации.

## Использование ИИ

Claude помогал готовить текст инструкции, команды и текст карточки. Сам выполнил: локальные ruff и pytest, введение и исправление дефекта, воспроизведение `FAIL types`, коммиты и push, открытие PR, скачивание красного и зелёного ZIP и сверку списка файлов.