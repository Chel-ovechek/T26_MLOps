# Карточка ЛР10

- Студент: Скворцов Никита Дмитриевич, группа Т.МО41, команда 1, GitHub @snikersito.
- Лабораторная: ЛР10, MLflow Model Registry: регистрация модели.
- Роль: владелец регистрации модели (регистрация версии, signature, интеграционный smoke на SQLite).
- Задача: #147 (общий issue #144), ветка `lr10/register-model`.
- PR: https://github.com/GundosCore/T26_MLOps/pull/155, в `skvortsov`. Стас сначала запросил изменения, потом одобрил коммит `8e5108d`.
- Коммиты: `a629cfb` (регистрация), `98d7095` (слой теста в conftest), `9bf6999` (первая попытка связать модель с прогоном), `8e5108d` (сверка SHA-256 модели). База: `368485c`, в нём gate из PR #153.
- Личный артефакт: `src/mlops_team1/registry_registration.py` и `tests/test_registry_integration.py`.

## Что реализовано

- `register_candidate`: читает `run-summary.json`, считает SHA-256 `prepared.csv`, вызывает `evaluate_gate` (модуль Владимира), загружает bundle и проверяет признаки `DepHour`, `IsWeekend` и что `predict_proba` конечен и лежит в [0, 1].
- Связь модели с оценённым прогоном: SHA-256 переданного `.joblib` должен совпасть с `model_sha256` из `run-summary.json`. Если поля нет или хеш другой, регистрация отклоняется до создания версии и alias. Дополнительно ROC AUC модели пересчитывается на тестовой части и сверяется с summary.
- Версия регистрируется в MLflow Model Registry на SQLite с signature и input example, теги версии: `validation_status`, `source_commit`, `data_sha256`, `quality_report`, `owner_team`, `release_status`, `prefect_run_id`, `model_sha256`. Теги читаются обратно и проверяются, после этого ставится alias `candidate`.
- Идемпотентность по тегу `model_sha256`: повтор с той же моделью возвращает ту же версию и не трогает `champion`. Другой `source_commit`, `data_sha256` или `prepared_run_id` у той же модели считается конфликтом происхождения.
- CI: шаг «Registry smoke» запускает `tests/test_registry_integration.py`, отчёт `reports/registry/*.json` попадает в артефакты. `tests/test_ci_contract.py` обновлён.
- Тесты (10): регистрация с signature, тегами и загрузкой по версии и `@candidate`; повтор; конфликт происхождения; отказ gate при пороге 1.1; сломанный bundle (2 случая); bundle с другим ROC AUC; bundle другого прогона с тем же ROC AUC; summary без `model_sha256`; сквозной путь от прогона Prefect до регистрации.

## Проверки и исправления

- До PR локально: `ruff` без замечаний, `tests/test_registry_integration.py` и `tests/test_ci_contract.py` 23 passed поверх gate из PR #153.
- Первый CI на PR упал: `1 failed, 361 passed, 1 skipped`, тест `tests/test_layers.py::test_every_test_has_exactly_one_layer`. Файл `test_registry_integration.py` не был в `LAYER_BY_FILE`. Локально не проявилось, потому что я гонял два файла, а не весь набор. Исправление `98d7095`: строка `"test_registry_integration": "pipeline"` в `tests/conftest.py`. После этого полный `pytest` 363 passed, CI на `98d7095`: `quality` и `container` success.
- Ревью Стаса, замечание 1: регистрация принимала корректный bundle от другого прогона, потому что SHA модели использовался только для поиска дубля. Первое исправление `9bf6999` пересчитывало ROC AUC и сверяло с summary. Полный `pytest` 364 passed.
- Ревью Стаса, замечание 2: на `9bf6999` ошибка осталась. У моделей на 60 и 100 деревьях ROC AUC одинаково 1.0, Registry принял чужую модель и передвинул `candidate`. Мой тест проверял только модель с другим ROC AUC, поэтому этот случай не поймал.
- Исправление `8e5108d`: flow пишет `model_sha256` оценённой модели в `run-summary.json`, регистрация его сверяет. Полный `pytest` 364 → 367 passed, `ruff` без замечаний. Стас проверил `8e5108d` у себя и одобрил.

## Не выполнено

- Ручные прогоны Prefect A и B на локальном сервере MLflow не запускал. Сквозной путь «прогон Prefect → регистрация» покрыт тестом `test_prefect_run_summary_registers_end_to_end`.
- Личный сценарий через CLI регистрации вручную не запускал. Сломанный bundle покрыт тестом `test_broken_bundle_is_reported_and_registry_unchanged`.

## Ревью

- Одобрил PR #153 Владимира (gate и release manifest) по описанию и CI, до локального запуска. Потом прогнал свои тесты поверх его gate: 23 passed.

## Инженерное решение и риск

- Решение: модель привязана к прогону через SHA-256 файла, записанный самим flow после обучения. Сравнение метрик для этого не годится: на маленьком наборе разные модели дают одинаковый ROC AUC 1.0, на этом я и ошибся в `9bf6999`.
- Цена решения: правка в `orchestration.py` (3 строки), это файл flow, не мой. Старые `run-summary.json` без `model_sha256` больше не регистрируются, нужен новый прогон flow.
- Риск: модель сохраняется через `cloudpickle` (`skops` отклонил типы bundle), а загрузка pickle выполняет код. Проверка SHA до загрузки в Registry сужает риск, но путь к модели должен задавать pipeline, а не внешний ввод.

## Использование ИИ

Claude написал код регистрации, тесты, правки `ci.yml`, `test_ci_contract.py`, `conftest.py` и `orchestration.py`, оба исправления по ревью, тексты PR, ответов Стасу и карточки. Первое исправление по ревью Claude сделал неполным (сверка ROC AUC), ошибку нашёл Стас. Сам выполнил: ветки, применение файлов, локальные `ruff` и полный `pytest`, коммиты, push, открытие PR #155 и #156, одобрение PR #153, ответы на ревью.