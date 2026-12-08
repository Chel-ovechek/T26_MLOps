# Карточка ЛР9

- Студент: Скворцов Никита Дмитриевич, группа Т.МО41, команда 1, GitHub @snikersito.
- Лабораторная: ЛР9, Оркестрация обучения. Тег `lr9-v1` указывает на коммит `622cae257592c1d08d6e36b9cf85f4433b518a04`.
- Роль: владелец validate и диагностики нарушения контракта. В ЛР8 я писал инструкцию по диагностике CI и воспроизводил отказ данных в CI, в ЛР9 делаю диагностику нарушения контракта внутри flow.
- Задача: #132 (общий issue #128), ветка `lr9/validation-diagnostics`.
- PR: https://github.com/GundosCore/T26_MLOps/pull/135, слит в `skvortsov` 4 декабря 2026, merge commit `9ae2c74678b02eb1a6a61940e519d9f8853909cc`.
- CI: https://github.com/GundosCore/T26_MLOps/actions/runs/47127821078, run ID 47127821078, коммит `6d8def309b6ae0d4f0480d3fea760fdc0cfa94c6`, `quality` и `container` success.
- Личный артефакт: `src/mlops_team1/stages/validation.py` (причина отказа в сообщении `ContractError`) и `tests/test_validation_stage.py` (тест стадии и интеграционный тест остановки цепочки).
- SHA реально запущенного кода: `6d8def309b6ae0d4f0480d3fea760fdc0cfa94c6`. Оба прогона запускались на этом коде до коммита, файлы после прогонов не менялись; база `31caa62`.

## Успешный run

- Flow run `alluring-cockatrice`, ID `efe2962a-04cd-4731-88da-17a0a9565daa`, каталог `reports/prefect/skvortsov-success-01`.
- Параметры: данные `tests/fixtures/flights_lr9_smoke.csv`, контракт `data/contract.json`, `n_estimators=80`, `max_depth=4`, `random_state=42`, `threshold=0.5`, `minimum_roc_auc=0.5`.
- Файлы: `01-validation.json`, `02-preprocessing.json`, `03-training.json`, `04-evaluation.json`, `prepared.csv`, `model.joblib`, `run-summary.json`.
- Происхождение: SHA-256 данных и подготовленного CSV `586bf386a156998c11ff98ce85910e9c9d6f2115a2e544456585b029bd57bb93`; модель `reports/prefect/skvortsov-success-01/model.joblib`, SHA-256 `660FE1A95EB0E040B2E0CD410626BF46CA0772B8C221DE44CBAF002457AF149D` (посчитан отдельно командой `Get-FileHash`, в `run-summary.json` его нет).
- Метрики на тесте: ROC AUC 1.0, precision 1.0, recall 1.0, F1 1.0. Gate (минимум ROC AUC 0.5) пройден. Значения 1.0 объясняются маленьким синтетическим набором: это smoke, а не оценка качества модели.

## Личный отказ

- Сценарий: отсутствующий столбец. Из `flights_lr9_smoke.csv` удалён `DepHour`, получен `reports/prefect/nikita-invalid-input.csv`.
- Run: flow `laughing-mushroom`, ID `c0673e48-ae99-4c2f-970d-0abc0c40d76e`, каталог `reports/prefect/nikita-missing-column-01`, task run `validate-ac0`.
- Состояние: первая упавшая task `validate`, flow Failed, код выхода 1.
- Первая ошибка: `ContractError: Data contract failed (required_columns: missing=['DepHour']; duplicates: 12 violation(s): ...). See reports\prefect\nikita-missing-column-01\01-validation.json`.
- Downstream: в каталоге только `01-validation.json` (`passed: false`, проверка `required_columns` с `missing=['DepHour']`). `prepared.csv`, `02-preprocessing.json`, модель, `03-training.json`, `04-evaluation.json` и `run-summary.json` не созданы.
- Причина: в данных нет обязательного столбца `DepHour`. Проверка `duplicates` упала как следствие: без `DepHour` строки стали одинаковыми, это не вторая причина.
- Retry: нет (`retries=0` у `validate`). Нарушение контракта детерминированное, повтор на тех же данных даст ту же ошибку и только потратит время.

## Исправление и проверки

- Было: `validate_stage` сохранял отчёт, но сообщение содержало только путь. Стало: в сообщении названия проваленных проверок, их детали и путь к отчёту; форма успешного результата не изменилась, оркестратор не правился.
- Локально до PR: `ruff check` и `ruff format --check` без замечаний (96 файлов), полный `pytest` 267 passed, `tests/test_validation_stage.py` 2 passed.

## Ревью

- Ревьюил PR #139 Екатерины. На её ветке (`da5ed46`) `tests/test_evaluation_stage.py` 3 passed. На временной копии сдвинул границу test в `evaluation.py:23`: при `validation_end - 1` и при `validation_end + 1` упали по 2 теста из 3 (`assert 5 == 4` и `assert 3 == 4` в `test_smoke_evaluates_four_held_out_rows`), после отката снова 3 passed. Запись отчёта после `ValueError` мутацией не проверял, только наличие и прохождение теста.

## Инженерное решение и риск

- Решение: отчёт записывается до `ContractError`, а ошибка включает причину. Альтернатива: возбудить ошибку сразу, но тогда диагностика пропадает вместе с упавшей стадией.
- Риск: частичный вывод при повторе. После отказа в каталоге остаётся `01-validation.json`, поэтому flow не пишет в существующий каталог (`FileExistsError`) и каждый прогон идёт в новый `--run-dir`.

## Использование ИИ

Claude помогал подготовить код правки, тесты, команды, мутации для ревью и текст карточки. Сам выполнил: создание ветки и проверку базы, установку окружения, запись файлов, `ruff` и `pytest`, личный сценарий и успешный прогон с чтением JSON, расчёт хеша модели, мутации на ветке Екатерины, коммит и push, открытие PR.
