# ЛР10. Соглашение для Registry

Учебное задание `3-lr10-task.md` задаёт требования. Здесь зафиксированы имена и форматы для параллельной работы команды. База обучения — `lr9-v1` (`622cae257592c1d08d6e36b9cf85f4433b518a04`).

## Окружение и входы

- Python 3.12. Из корня репозитория выполните `python -m pip install -e ".[dev,tracking,orchestration]"`, затем `python -m pip check`.
- Registered model — `team-1-flight-delay-classifier`, владелец — `team-1`. Каждый использует свою временную SQLite и каталог артефактов. Для общего прогона оператор использует одну отдельную SQLite на всю последовательность.
- Локальный сервер, из корня репозитория в отдельном терминале:

  ```text
  mlflow server --backend-store-uri sqlite:///mlflow.db --artifacts-destination ./mlartifacts --host 127.0.0.1 --port 5000
  ```

- На Windows в клиентском PowerShell выполните `$env:PYTHONIOENCODING = 'utf-8'` перед командами с HTTP MLflow. В окружении с CP1251 клиент может завершиться ошибкой при выводе ссылки на уже записанный run.
- Для smoke используйте `tests/fixtures/flights_lr9_smoke.csv` и `data/contract.json`. Пример двух независимых обучений:

  ```text
  python -m mlops_team1.orchestration --data tests/fixtures/flights_lr9_smoke.csv --contract data/contract.json --run-dir reports/prefect/lr10-a --model models/lr10-a.joblib --n-estimators 60 --minimum-roc-auc 0.5
  python -m mlops_team1.orchestration --data tests/fixtures/flights_lr9_smoke.csv --contract data/contract.json --run-dir reports/prefect/lr10-b --model models/lr10-b.joblib --n-estimators 100 --minimum-roc-auc 0.5
  ```

- В каждом запуске нужны отдельные свободные пути `--run-dir` и `--model`. Запишите вывод `git rev-parse HEAD` перед обучением. Это значение для `--source-commit`. Из `run-summary.json` берём `run_id` Prefect, `quality_gate.passed`, `prepared_sha256`, `test_metrics.roc_auc` и параметры обучения. При отказе Prefect на оценке доказательство лежит в `04-evaluation.json`.
- В Git храним код и очищенные доказательства. Локальные CSV из прогонов, bundle, базы SQLite и MLflow artifacts остаются в рабочих каталогах.

## Gate и manifest — Владимир

В `src/mlops_team1/registry_gate.py`:

- `evaluate_gate(summary, *, prepared_sha256, source_commit, minimum_roc_auc)` — чистая функция. На вход подаётся SHA-256 фактического файла `prepared.csv`. Возвращает JSON-совместимый словарь с `passed` (bool), `roc_auc` (число либо null, если прочитать не удалось), `minimum_roc_auc` (число либо null для невалидного порога), `errors` (список причин). Принимает только буквальное `true` upstream gate, конечную метрику не ниже порога, совпадающий prepared SHA-256 и полный 40-символьный Git SHA. Конечный порог 1.1 допустим для воспроизведения отказа.
- `build_release_manifest(*, model_name, model_version, previous_champion_version, mlflow_run_id, source_commit, data_sha256, quality_gate, decision)` — чистая функция. Версии — строки, для первого выпуска `previous_champion_version = None`. На выходе все поля §13 задания, включая вычисленный exact `resolved_model_uri`. Из `quality_gate` переносим `passed`, `minimum_roc_auc` и фактическую `roc_auc`; из `decision` — `status`, `approved_by` и для отката `reason`. Состав полей явный. Отчёт не включает входные данные, секреты и абсолютные локальные пути.
- Тесты в `tests/test_registry_gate.py` и `tests/test_release_manifest.py` запускаются без MLflow API.

## Регистрация — Никита

В `src/mlops_team1/registry_registration.py` функция `register_candidate` принимает именованные аргументы `tracking_uri`, `model_name`, `owner_team`, `model_path`, `data_path`, `summary_path`, `source_commit`, `minimum_roc_auc`, `output_path` и возвращает код процесса. Пути передаются как `Path`. Сначала вызывается gate Владимира, затем загружается bundle через `load_bundle` и проверяется конечный `predict_proba` в диапазоне [0, 1]. Для signature используйте вход из двух признаков `DepHour` и `IsWeekend` и выход выбранного метода предсказания. Эти же два признака составляют безопасный input example.

Для принятой модели создаётся MLflow run. В нём сохраняются метрика `test_roc_auc` и параметр `minimum_roc_auc`. Модель логируется с signature, затем создаётся model version. Обязательные **version tags**:

| Tag | Значение |
| --- | --- |
| `validation_status` | `passed` для принятой версии |
| `source_commit` | SHA коммита обучения |
| `data_sha256` | SHA-256 `prepared.csv` |
| `quality_report` | Относительный путь к отчёту оценки |
| `owner_team` | `team-1` |
| `release_status` | Сначала `candidate`, далее `approved` или `rolled_back` |

Дополнительно `prefect_run_id` связывает версию с исходным Prefect run, `model_sha256` позволяет найти повторную отправку того же bundle. Сверяем tags чтением из Registry перед назначением `candidate`. Повтор той же принятой модели возвращает её exact version при совпадающем происхождении и не создаёт дубликат. При повторном запросе alias продолжают указывать на текущие версии. При конфликте происхождения возвращаем ошибку. Успешный JSON включает `model_name`, `model_version`, `mlflow_run_id`, `prefect_run_id`, `source_commit`, `data_sha256`, `resolved_model_uri`, `quality_gate`. При отказе код ненулевой, JSON содержит причину и результат gate, alias выпуска остаётся на прежней версии.

SQLite smoke создаёт временную БД и каталог артефактов. В `tests/test_registry_integration.py` проверяются регистрация, чтение signature и тегов, а также разрешение `models:/<name>/<version>` и `models:/<name>@candidate` в одну версию. В CI проверка идёт в job `quality`. Диагностика Registry — только очищенные JSON.

## Выпуск и откат — Станислав

В `src/mlops_team1/registry.py` общий CLI `register`, `promote`, `rollback`. `register` делегирует функции Никиты. Параметры CLI берём из задания, для `promote` явно передаём также `--reviewed-version`. Одобрение человека относится к точной версии. Оператор сверяет факт независимого review перед запуском. Имя в `--approved-by` фиксирует, кто проверил версию.

Перед сменой `champion` прочитайте текущую версию, проверьте `validation_status=passed`, происхождение, signature, тестовое предсказание и повторно разрешите `candidate`. При расхождении с reviewed version операция должна завершаться отказом. Порог и фактическую метрику берите из принятого отчёта регистрации или MLflow run. После смены alias повторно прочитайте его, выполните smoke и сформируйте manifest из Registry и фактического решения. Для rollback требуется существующая exact target version. После отката загрузите `@champion`, запишите восстановленную версию и сохраните историю. Тесты операций — в `tests/test_registry_release.py`.

## Личная диагностика — Екатерина

Подготовить `docs/lr10/rollback-diagnostics.md` с воспроизводимым сценарием отсутствующей target version, ненулевым кодом и проверкой exact version по `@champion` до и после. Черновик можно готовить сразу, прогон выполнить после появления CLI.

## Общая приёмка

1. Зарегистрировать два разных артефакта. Проверить обе версии через MLflow UI и клиент, записать связь Git SHA, хеша, Prefect run и MLflow run с model version.
2. Выпустить A, затем B после независимой проверки каждой exact version. Сохранить `previous_champion_version` и результат smoke.
3. Воспроизвести rejected gate при действующем `champion` и прочитать alias до и после. Откатить B на A, загрузить `@champion` и сохранить rollback manifest.
4. После зелёного CI и приёмки с чистого клона подготовить `lr10-v1`. Для защиты у каждого своя issue, технический артефакт с ревью, сценарий и evidence card.
