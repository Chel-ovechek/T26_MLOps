# Карточка ЛР10

- Студент: Скворцов Никита Дмитриевич, группа Т.МО41, команда 1, GitHub @snikersito.
- Лабораторная: ЛР10, MLflow Model Registry: регистрация модели.
- Роль: владелец регистрации модели (регистрация версии, signature, интеграционный smoke на SQLite).
- Задача: #147 (общий issue #144), ветка `lr10/register-model`.
- PR: https://github.com/GundosCore/T26_MLOps/pull/155, в `skvortsov`, на момент написания открыт.
- Коммиты: `a629cfb` (feat: регистрация), `98d7095` (test: слой теста в conftest). База: `368485c`, в нём gate из PR #153.
- Личный артефакт: `src/mlops_team1/registry_registration.py` и `tests/test_registry_integration.py`.

## Что реализовано

- `register_candidate`: читает `run-summary.json`, считает SHA-256 `prepared.csv`, вызывает `evaluate_gate` (модуль Владимира), загружает bundle и проверяет признаки `DepHour`, `IsWeekend` и что `predict_proba` конечен и лежит в [0, 1].
- Версия модели регистрируется в MLflow Model Registry на SQLite вместе с signature и input example, теги версии: `validation_status`, `source_commit`, `data_sha256`, `quality_report`, `owner_team`, `release_status`, `prefect_run_id`, `model_sha256`. Теги читаются обратно и проверяются, после этого ставится alias `candidate`.
- Идемпотентность по тегу `model_sha256`: повторный запуск с той же моделью возвращает ту же версию и не трогает alias `champion`. Если у той же модели другой `source_commit`, `data_sha256` или `prefect_run_id`, это ошибка конфликта происхождения.
- Результат пишется в JSON (статусы `registered`, `rejected`, `error`), код выхода 0 или 1.
- CI: шаг «Registry smoke» запускает `tests/test_registry_integration.py`, отчёт `reports/registry/*.json` попадает в артефакты `Upload diagnostics`. `tests/test_ci_contract.py` обновлён под новый шаг.
- Тесты (6): регистрация с проверкой signature и тегов и загрузка по точной версии и по `@candidate`; повтор сохраняет версию и `champion`; конфликт происхождения; отказ gate при пороге 1.1 оставляет реестр пустым; сломанный bundle (пустой файл и текстовый файл вместо модели) даёт ошибку и не меняет реестр.

## Проверки и исправление

- До PR локально: `ruff check` и `ruff format --check` без замечаний, `tests/test_registry_integration.py` и `tests/test_ci_contract.py` дали 23 passed поверх gate из PR #153.
- Первый прогон CI на PR упал: `1 failed, 361 passed, 1 skipped`. Упал `tests/test_layers.py::test_every_test_has_exactly_one_layer`: файл `test_registry_integration.py` не был указан в `LAYER_BY_FILE` в `tests/conftest.py`. Локально это не проявилось, потому что я запускал только два файла, а не весь набор.
- Исправление (коммит `98d7095`): в `tests/conftest.py` добавлена строка `"test_registry_integration": "pipeline"`. Это единственное изменение файла, так же поступил Владимир в PR #153. После исправления полный `pytest` локально: 363 passed, `ruff check` и `ruff format --check` без замечаний.
- CI на PR #155 после исправления (коммит `98d7095`): `quality` и `container` success.

## Не выполнено

- Два прогона Prefect (A и B) на smoke-CSV и локальном сервере MLflow я не запускал.
- Личный сценарий (текст или пустой файл вместо `model.joblib` при активном champion через CLI регистрации) вручную не запускал. Автоматический вариант покрыт тестом `test_broken_bundle_is_reported_and_registry_unchanged`.

## Ревью

- Одобрил PR #153 Владимира (gate и release manifest). Одобрение поставил по описанию PR и CI, до локального запуска. После этого локально прогнал свои тесты поверх его gate: 23 passed.

## Инженерное решение и риск

- Решение: идемпотентность по `model_sha256`. Повторная регистрация той же модели не создаёт новую версию, а несовпадение происхождения считается ошибкой, а не тихой перезаписью. Модель сохраняется через `cloudpickle`: `skops` отклонил типы bundle как недоверенные.
- Риск: загрузка pickle выполняет код, поэтому регистрация допустима только для bundle, который сделал наш же pipeline. Если путь к модели подменят, регистрация выполнит чужой код. Защита здесь только в проверке SHA-256 и в том, что путь задаёт CI или владелец пайплайна.

## Использование ИИ

Claude (Sonnet) написал код `registry_registration.py`, тесты, правки `ci.yml` и `test_ci_contract.py`, подсказал причину падения CI и правку `conftest.py`, составил текст PR и карточки. В своей среде Claude гонял тесты с временной заглушкой gate, в репозиторий она не попала. Сам выполнил: создание ветки, применение файлов, локальные `ruff` и `pytest`, коммиты, публикацию ветки, открытие PR #155, одобрение PR #153.