# Карточка доказательств ЛР9 — Atomic preprocessing and transient retry

## 1. Общая информация

| Поле                      | Значение                                                 |
| ------------------------- | -------------------------------------------------------- |
| Студент                   | Владимир Псюрников (`Chel-ovechek`)                      |
| Группа                    | Т.МО41                                                   |
| Команда                   | 1                                                        |
| Лабораторная работа       | ЛР9                                                      |
| Роль                      | Atomic preprocessing and transient retry                 |
| Репозиторий               | `GundosCore/T26_MLOps`                                   |
| Рабочая ветка             | `lr9/preprocess-retry`                                   |
| PR                        | [#137](https://github.com/GundosCore/T26_MLOps/pull/137) |
| Issues                    | #128, #130                                               |
| Версия командного решения | `lr9-v1`                                                 |
| Commit командной версии   | `622cae257592c1d08d6e36b9cf85f4433b518a04`               |
| Commit реализации в PR    | `dcee051fd3af2766deb6472960823fb5ddf29d16`               |
| Merge commit              | `dc0d53d7c8b5347c4be839ad17ab901ad0cdc6cc`               |

PR #137 объединён в командную ветку `psyurnikov` 4 декабря 2026 года. Изменения одобрены тимлидом.

## 2. Отличие роли от ЛР8

В ЛР8 роль Contract test engineer была связана с проверкой GitHub Actions workflow: триггеров CI, permissions, порядка выполнения jobs и команд отдельных шагов.

В ЛР9 задача была связана с прикладной логикой ML-пайплайна:

- обеспечить атомарную запись результата preprocessing;
- исключить использование частично записанного `prepared.csv`;
- реализовать повтор только для временных ошибок preprocessing;
- проверить поведение повторных попыток и отсутствие retry для обычных ошибок.

Таким образом, ЛР8 проверяла корректность CI-конфигурации, а ЛР9 — надёжность выполнения стадий обработки данных.

## 3. Реализованные изменения

Изменены файлы:

- `src/mlops_team1/orchestration.py`
- `src/mlops_team1/stages/preprocessing.py`
- `tests/test_prefect_retry.py`
- `tests/test_preprocessing_stage.py`

### Атомарная запись preprocessing

Результат preprocessing сначала записывается во временный файл в том же каталоге, что и целевой `prepared.csv`.

Последовательность:

1. Запись данных во временный файл.
2. Вызов `flush()` и `os.fsync()`.
3. Атомарная замена целевого файла через `os.replace()`.
4. Удаление временного файла при возникновении ошибки.

Это предотвращает появление частично записанного целевого файла при обычной ошибке во время записи.

После preprocessing формируется `02-preprocessing.json` с путём к результату, количеством строк и SHA-256.

Проверено сохранение схемы и порядка строк.

### Повторные попытки

Добавлено исключение `TransientPreprocessingError`.

Для задачи preprocessing настроены:

- `retries=2`;
- `retry_delay_seconds=0.1`;
- `retry_condition_fn=_retry_only_transient_preprocessing`;
- `cache_policy=NO_CACHE`.

Повтор выполняется только для `TransientPreprocessingError`. Обычные `OSError` и `ValueError` не должны приводить к повторному запуску.

Для остальных задач flow количество повторов оставлено равным нулю.

Добавлен параметр CLI `--simulate-transient-failure`: первая попытка искусственно завершается временной ошибкой, следующая выполняется успешно.

## 4. Проверка тестами

Проверены следующие сценарии:

- атомарная запись результата preprocessing;
- сохранение схемы и порядка строк;
- очистка временного файла при ошибке;
- повтор preprocessing после `TransientPreprocessingError`;
- отсутствие повтора для обычных ошибок.

Результаты целевых тестов:

| Тестовый файл                       | Результат |
| ----------------------------------- | --------: |
| `tests/test_preprocessing_stage.py` |  2 passed |
| `tests/test_prefect_retry.py`       |  2 passed |

Полный набор проверок перед отправкой PR:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest -q
```

Результаты:

- Ruff: passed;
- форматирование: 97 files already formatted;
- pytest: 268 passed, 1 skipped;
- код завершения pytest: 0.

## 5. CI и review

CI run: `47173559730`.

Результаты jobs:

- `quality` — success;
- `container` — success.

Тимлид проверил:

- атомарную запись `prepared.csv`;
- сохранение порядка строк;
- совпадение SHA-256 исходных и подготовленных данных;
- повтор только для `TransientPreprocessingError`;
- отсутствие повторов для обычных `OSError` и `ValueError`.

Блокирующих замечаний после проверки не осталось.

## 6. Обычный успешный запуск Prefect на lr9-v1

Для проверки штатного сценария flow запущен без параметра `--simulate-transient-failure`.

Перед запуском проверен SHA текущего кода:

```powershell
git rev-parse HEAD
```

Результат:

```text
622cae257592c1d08d6e36b9cf85f4433b518a04
```

Запуск выполнен в состоянии detached HEAD на теге `lr9-v1`, рабочее дерево было чистым.

Команда запуска:

```powershell
$runDir = "reports/prefect/lr9-v1-success-02"

git rev-parse HEAD

.\.venv\Scripts\python.exe -m mlops_team1.orchestration --data tests/fixtures/flights_lr9_smoke.csv --contract data/contract.json --run-dir $runDir --model "$runDir/model.joblib" --n-estimators 80 --max-depth 4 --random-state 42 --threshold 0.5 --minimum-roc-auc 0.5
```

Данные запуска из `run-summary.json`:

| Поле                     | Значение                                   |
| ------------------------ | ------------------------------------------ |
| Flow                     | `flight-delay-training`                    |
| Run name                 | `misty-bat`                                |
| Run ID                   | `04ec7128-b4db-4cd7-9ac4-e0c198022044`     |
| SHA кода                 | `622cae257592c1d08d6e36b9cf85f4433b518a04` |
| Каталог запуска          | `reports/prefect/lr9-v1-success-02`        |
| Входной файл             | `tests/fixtures/flights_lr9_smoke.csv`     |
| Контракт                 | `data/contract.json`                       |
| Стадии                   | validate, preprocess, train, evaluate      |
| Количество строк fixture | 24                                         |
| Итог flow                | Completed                                  |
| Итог quality gate        | passed                                     |

Параметры модели:

| Параметр          | Значение |
| ----------------- | -------: |
| `n_estimators`    |       80 |
| `max_depth`       |        4 |
| `random_state`    |       42 |
| `threshold`       |      0.5 |
| `minimum_roc_auc` |      0.5 |

SHA-256:

```text
data_sha256:
586bf386a156998c11ff98ce85910e9c9d6f2115a2e544456585b029bd57bb93

prepared_sha256:
586bf386a156998c11ff98ce85910e9c9d6f2115a2e544456585b029bd57bb93
```

Хеши совпадают: preprocessing сохранил содержимое данных.

Метрики smoke-run:

| Метрика   | Значение |
| --------- | -------: |
| ROC AUC   |      1.0 |
| Precision |      1.0 |
| Recall    |      1.0 |
| F1        |      1.0 |

Quality gate:

- threshold: `0.5`;
- minimum ROC AUC: `0.5`;
- passed: `true`.

Все стадии flow завершились успешно. Run ID, параметры и результаты подтверждены `run-summary.json`, а SHA кода зафиксирован непосредственно перед запуском.

Метрики получены на небольшой тестовой fixture из 24 строк. Их нельзя интерпретировать как оценку качества модели на реальных данных.

## 7. Запуск с имитацией временной ошибки на lr9-v1

Для проверки retry использован параметр `--simulate-transient-failure`.

Перед запуском повторно проверен SHA текущего кода:

```powershell
git rev-parse HEAD
```

Результат:

```text
622cae257592c1d08d6e36b9cf85f4433b518a04
```

Запуск также выполнен на теге `lr9-v1` в состоянии detached HEAD.

Каталог запуска:

```text
reports/prefect/lr9-v1-retry-02
```

Команда:

```powershell
$runDir = "reports/prefect/lr9-v1-retry-02"

git rev-parse HEAD

.\.venv\Scripts\python.exe -m mlops_team1.orchestration --data tests/fixtures/flights_lr9_smoke.csv --contract data/contract.json --run-dir $runDir --model "$runDir/model.joblib" --n-estimators 80 --max-depth 4 --random-state 42 --threshold 0.5 --minimum-roc-auc 0.5 --simulate-transient-failure
```

Данные запуска из `run-summary.json`:

| Поле             | Значение                                   |
| ---------------- | ------------------------------------------ |
| Flow             | `flight-delay-training`                    |
| Run name         | `mutant-wildcat`                           |
| Run ID           | `b1f72877-543b-4203-80f9-34f7031edf85`     |
| SHA кода         | `622cae257592c1d08d6e36b9cf85f4433b518a04` |
| Каталог запуска  | `reports/prefect/lr9-v1-retry-02`          |
| Fixture          | `tests/fixtures/flights_lr9_smoke.csv`     |
| Контракт         | `data/contract.json`                       |
| Количество строк | 24                                         |
| Итог flow        | Completed                                  |
| Quality gate     | passed                                     |

Параметры запуска:

- `n_estimators=80`;
- `max_depth=4`;
- `random_state=42`;
- `threshold=0.5`;
- `minimum_roc_auc=0.5`;
- `--simulate-transient-failure`.

Подтверждённая последовательность из логов Prefect:

1. Первая попытка preprocessing завершилась исключением `TransientPreprocessingError`.
2. Prefect сообщил `Retry 1/2` и запланировал повтор через 0.1 секунды.
3. Вторая попытка preprocessing завершилась успешно.
4. Training и evaluation завершились успешно.
5. Flow получил статус `Completed`.

Фрагмент сообщения Prefect:

```text
Task run failed with exception:
TransientPreprocessingError(
    'Simulated transient preprocessing failure; marker created at ...\\.retry-once'
)

Retry 1/2 will start 0.1 second(s) from now
```

После повтора preprocessing успешно обработал 24 строки.

SHA-256 исходного и подготовленного файла:

```text
586bf386a156998c11ff98ce85910e9c9d6f2115a2e544456585b029bd57bb93
```

В `run-summary.json` указаны:

- `data_sha256` — `586bf386a156998c11ff98ce85910e9c9d6f2115a2e544456585b029bd57bb93`;
- `prepared_sha256` — `586bf386a156998c11ff98ce85910e9c9d6f2115a2e544456585b029bd57bb93`.

Метрики smoke-run:

| Метрика   | Значение |
| --------- | -------: |
| ROC AUC   |      1.0 |
| Precision |      1.0 |
| Recall    |      1.0 |
| F1        |      1.0 |

Quality gate:

- threshold: `0.5`;
- minimum ROC AUC: `0.5`;
- passed: `true`.

Созданные артефакты:

- `.retry-once`;
- `01-validation.json`;
- `02-preprocessing.json`;
- `03-training.json`;
- `04-evaluation.json`;
- `prepared.csv`;
- `model.joblib`;
- `run-summary.json`.

Таким образом, повторный запуск подтверждён логами Prefect и результатами flow. SHA кода для этого сценария также зафиксирован непосредственно перед запуском.

## 8. Инженерные решения и риски

### Почему используется атомарная замена

Альтернативный вариант — записывать данные непосредственно в `prepared.csv`.

Недостаток такого подхода: при прерывании записи целевой файл может остаться частично записанным. Следующая стадия пайплайна может принять его за готовый результат.

Использование временного файла и `os.replace()` позволяет сначала полностью подготовить результат, а затем заменить целевой файл одной операцией.

Реализация использует `flush()`, `fsync()` и атомарную замену файла. При этом отдельный `fsync` каталога не выполняется, поэтому не следует считать решение абсолютной гарантией сохранности при внезапном отключении питания.

### Почему retry ограничен отдельным исключением

Повторять любую ошибку опасно: постоянные ошибки данных или программной логики не исчезнут при повторном запуске.

Поэтому retry применяется только к `TransientPreprocessingError`. Это ограничивает повторы ожидаемыми временными сбоями и не маскирует обычные ошибки.

## 9. Использование ИИ

ChatGPT использовался как вспомогательный инструмент:

- для разбора требований лабораторной работы;
- обсуждения реализации атомарной записи и retry policy;
- подготовки и анализа тестовых сценариев;
- помощи с документацией и оформлением доказательств.

Самостоятельно проверены:

- реализация атомарной записи;
- условия повторного запуска;
- отсутствие retry для обычных ошибок;
- сохранение схемы и порядка строк;
- совпадение SHA-256 исходного и подготовленного файла;
- результаты pytest и Ruff;
- успешное выполнение CI;
- фактические запуски Prefect на `lr9-v1` с обычным сценарием и имитацией временной ошибки.

## 10. Итог

В рамках ЛР9 реализованы и проверены атомарная запись результата preprocessing и контролируемые повторные попытки для временных ошибок.

Подтверждены два сценария на одной и той же командной версии `lr9-v1` с SHA `622cae257592c1d08d6e36b9cf85f4433b518a04`:

1. Обычный запуск `misty-bat` — все стадии завершены, quality gate пройден.
2. Запуск `mutant-wildcat` с имитацией временного сбоя — первая попытка завершилась `TransientPreprocessingError`, Prefect выполнил повтор, flow завершился успешно.

Для обоих запусков зафиксированы Run ID, SHA кода, параметры, результаты и каталоги с JSON-доказательствами.

Тесты, статические проверки и CI прошли. Изменения объединены в командную ветку через PR #137.
