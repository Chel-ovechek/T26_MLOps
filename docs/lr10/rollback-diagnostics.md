# Проверка отказа rollback при отсутствии целевой версии

Цель — убедиться, что ошибочный положительный номер версии вызывает отказ до изменения действующего `@champion`. Использовать отдельный локальный сервер MLflow с SQLite, уже выпущенным champion и подготовленным CSV именно этой версии. [Задача #148](https://github.com/GundosCore/T26_MLOps/issues/148)

## Поднять отдельную SQLite и выпустить контрольную версию

Из корня синхронизированного репозитория в Bash (Python 3.12):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev,tracking,orchestration]'
export MLFLOW_TRACKING_URI=http://127.0.0.1:15010
export MLFLOW_REGISTRY_URI="$MLFLOW_TRACKING_URI"
export MODEL_NAME=team-1-flight-delay-classifier
RUN=$(mktemp -d)
export PREFECT_HOME="$RUN/prefect"
export PREPARED_CSV="$RUN/flow/prepared.csv"
mlflow server --backend-store-uri "sqlite:///$RUN/mlflow.db" \
  --artifacts-destination "$RUN/artifacts" --host 127.0.0.1 --port 15010 --workers 1 \
  > "$RUN/server.log" 2>&1 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT
for i in {1..120}; do
  if curl -fsS "$MLFLOW_TRACKING_URI/health"; then break; fi
  sleep 1
done
curl -fsS "$MLFLOW_TRACKING_URI/health" || exit 1

python -m mlops_team1.orchestration --data tests/fixtures/flights_lr9_smoke.csv \
  --contract data/contract.json --run-dir "$RUN/flow" --model "$RUN/model.joblib" \
  --n-estimators 80 --minimum-roc-auc 0.5 || exit 1

SOURCE_COMMIT=$(git rev-parse HEAD)
python -m mlops_team1.registry register --tracking-uri "$MLFLOW_TRACKING_URI" \
  --model-name "$MODEL_NAME" --owner-team team-1 --model "$RUN/model.joblib" \
  --data "$PREPARED_CSV" --summary "$RUN/flow/run-summary.json" \
  --source-commit "$SOURCE_COMMIT" --minimum-roc-auc 0.5 --output "$RUN/register.json" || exit 1
VERSION=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["model_version"])' "$RUN/register.json")
APPROVER=local-drill-only
python -m mlops_team1.registry promote --tracking-uri "$MLFLOW_TRACKING_URI" \
  --model-name "$MODEL_NAME" --data "$PREPARED_CSV" --reviewed-version "$VERSION" \
  --approved-by "$APPROVER" --output "$RUN/promote.json" || exit 1
```

`local-drill-only` используется только для контрольного выпуска в одноразовой базе. Это не одобрение командного релиза реальным ревьюером.

## Зафиксировать исходное состояние

В том же сеансе Bash сохранить снимок версии и выбрать отсутствующую цель по всем страницам выдачи. Если контрольная версия уже выпущена на отдельном стенде, указать его адрес и путь к соответствующему prepared.csv.

```bash
: "${PREPARED_CSV:?Укажите prepared.csv текущего champion}" "${APPROVER:?Укажите логин проверяющего}"
export PREPARED_CSV
mkdir -p reports/releases
DRILL=$(mktemp -d reports/releases/missing-target-XXXXXX)
cat > "$DRILL/snapshot.py" <<'PY'
import hashlib
import json
import os
from pathlib import Path
from mlflow import MlflowClient

client = MlflowClient(tracking_uri=os.environ["MLFLOW_TRACKING_URI"])
name = os.environ["MODEL_NAME"]
champion = client.get_model_version_by_alias(name, "champion")
versions = []
token = None
while True:
    page = client.search_model_versions(f"name = '{name}'", page_token=token)
    versions.extend(int(v.version) for v in page)
    token = page.token
    if not token:
        break
print(json.dumps(dict(model_name=name, version=champion.version, mlflow_run_id=champion.run_id,
                      resolved_model_uri=f"models:/{name}/{champion.version}",
                      release_status=champion.tags["release_status"],
                      registered_versions=sorted(versions),
                      source_commit=champion.tags["source_commit"],
                      prefect_run_id=champion.tags["prefect_run_id"],
                      data_sha256=champion.tags["data_sha256"], missing=max(versions) + 1)))
assert hashlib.sha256(Path(os.environ["PREPARED_CSV"]).read_bytes()).hexdigest() == champion.tags["data_sha256"]
PY
python "$DRILL/snapshot.py" > "$DRILL/before.json" || exit 1
TARGET_MISSING=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["missing"])' "$DRILL/before.json")
```

## Выполнить один откат и перечитать alias

```bash
code=0
python -m mlops_team1.registry rollback --tracking-uri "$MLFLOW_TRACKING_URI" \
  --model-name "$MODEL_NAME" --target-version "$TARGET_MISSING" --data "$PREPARED_CSV" \
  --reason missing-target-drill --approved-by "$APPROVER" --output "$DRILL/failure.json" \
  > "$DRILL/stdout.txt" 2> "$DRILL/stderr.txt" || code=$?
printf '%s\n' "$code" > "$DRILL/exit-code.txt"
python "$DRILL/snapshot.py" > "$DRILL/after.json" || exit 1
cat "$DRILL/exit-code.txt" "$DRILL/stderr.txt"
test "$code" -eq 1 || exit 1
grep -Fx "Ошибка rollback: Версия $TARGET_MISSING модели $MODEL_NAME не найдена." \
  "$DRILL/stderr.txt" || exit 1
test ! -e "$DRILL/failure.json" || exit 1
cmp "$DRILL/before.json" "$DRILL/after.json" || exit 1
```

Код 1 сам по себе не подтверждает сценарий. Нужна точная диагностика об отсутствующей версии, а не ошибка доступа к серверу, чтения CSV или загрузки bundle. Этот отказ печатается в stderr; переданный путь `--output` не создаётся. Если снимки различаются, сохраните оба до любой повторной попытки.

## Фактический результат

Прогон 7 декабря 2026 года в одноразовой SQLite: Python 3.12.16, SQLite 3.53.1, MLflow 3.18.0, Prefect 3.9.6. Код обучения и Registry совпадал с `main` на `1a38d8d6241967322b8e799858e01c2cd899096d`. Новый Prefect run `122ec9b0-4825-43df-9b70-3d30a5997279` завершился со статусом Completed. Тестовая ROC AUC 1.0 при минимуме 0.5 относится к smoke-фикстуре, а не к оценке модели на рабочих данных.

| Проверка | Наблюдение |
| --- | --- |
| Модель | `team-1-flight-delay-classifier` |
| Register и promote | Оба завершились с кодом 0; зарегистрирована и выпущена версия 1 |
| Цель rollback | `2`, при существующих версиях `[1]` |
| Результат rollback | Код процесса `1`; stderr: `Ошибка rollback: Версия 2 модели team-1-flight-delay-classifier не найдена.` |
| Чтение exact target через HTTP | `404 Not Found` |
| Exact `champion` до → после | `models:/team-1-flight-delay-classifier/1` → тот же URI |
| MLflow run ID до → после | `79ad47d251194e8593ab7824f9809861` → тот же ID |
| Статус версии и manifest | `release_status=approved` до и после; файл `failure.json` не создан |

MLflow вернул HTTP 200 на чтение `champion` до и после запроса отсутствующей версии. Снимки совпали побайтно. Это проверка отказа до изменения alias, а не испытание успешного отката между двумя версиями.

[Снимки и диагностика одного прогона](evidence/issue-148-rollback.json) · [Evidence card](../evidence/lr10-evidence-card-ekaterinagolowatenko.md) · [PR #151](https://github.com/GundosCore/T26_MLOps/pull/151)

Первый черновик ссылался на подготовительный Prefect run `362bfc87-98eb-48ce-9e5f-3918571bf223`. Это отдельный прежний прогон, не использованный для выпуска контрольной версии здесь.
