# Индивидуальная карточка доказательств — ЛР8

## 1. Данные студента

- **ФИО:** Псюрников Владимир
- **Группа:** Т.МО41
- **Команда:** 1
- **GitHub:** [Chel-ovechek](https://github.com/Chel-ovechek)
- **Репозиторий:** [GundosCore/T26_MLOps](https://github.com/GundosCore/T26_MLOps)

## 2. Контрольная точка лабораторной работы

- **Лабораторная работа:** ЛР8 «Непрерывная интеграция и quality gates»
- **Git-тег:** `lr8-v1`
- **Итоговый commit:** `1a2b3aae5aa6a1cbc9759f0e8aaa71be14fefd39` («docs: зафиксировать приёмку ЛР8 и добавить карточку ЛР7»). Проверено: `git rev-parse "lr8-v1^{commit}"` выводит этот же SHA.
- **Основа моей работы:** `main` команды после принятия PR #117 («chore: настроить базовый CI и quality gates (ЛР8)»), commit `ef65162434db8a596a51bed177b0f529308b5f82`; мой первый коммит создан прямо поверх него.
- **Образ:** в ЛР8 командный образ не публикуется. По `docs/ci/lr8-acceptance.md` (на теге) job `container` собирает образ с тегом `mlops-flight-delay:<полный SHA checkout>`, шаг `docker image inspect` выводит Image ID в лог run, образ остаётся на runner.

Мой PR #121 слит в именную ветку `psyurnikov`, коммит `a6e2263` (последний коммит PR). Проверено: `git merge-base --is-ancestor a6e2263 lr8-v1` завершается с кодом 0, то есть коммит входит в историю тега.

## 3. Роль и распределение ответственности

**Роль в ЛР8: Contract test engineer для GitHub Actions** (контракт CI отдельным набором pytest-тестов).

В ЛР7 я проверял контракт HTTP API и схемы OpenAPI (`tests/test_api_contract.py`, `tests/test_openapi_contract.py`). В ЛР8 объект проверки сменился: тестируется конфигурация автоматизации, файл `.github/workflows/ci.yml`.

Ревью по ЛР8:

- мой PR #121 ревьюила Екатерина: [первое ревью](https://github.com/GundosCore/T26_MLOps/pull/121#pullrequestreview-6119796153) (замечание), [повторное ревью коммита a6e2263](https://github.com/GundosCore/T26_MLOps/pull/121#pullrequestreview-6127409643) (одобрено);
- я ревьюил PR Никиты #122 «docs: описать диагностику CI (ЛР8)» (по issue #116): [моё ревью](https://github.com/GundosCore/T26_MLOps/pull/122#pullrequestreview-6126735225). Проверено: PR сверен с его базовой веткой `skvortsov`; документация соответствует конфигурации CI на базовом коммите `ef65162`; проверены инструкции по поиску запуска, скачиванию и анализу отчётов и описание воспроизведённого дефекта с фактическим красным run `46517120087`; отсутствие `tests/ci.xml` и OpenAPI-отчёта в красном артефакте объяснено тем, что эти шаги не выполнялись после падения `Validate data contract`, и это отражено в разделе 5 его документа. Блокирующих замечаний нет, ревью завершено как Approve.

## 4. Личная задача

- **Общая issue:** [#112](https://github.com/GundosCore/T26_MLOps/issues/112)
- **Личная issue:** [#114](https://github.com/GundosCore/T26_MLOps/issues/114)
- **Личный PR:** [#121](https://github.com/GundosCore/T26_MLOps/pull/121) «test: add CI workflow contract tests (ЛР8)»
- **Base:** `GundosCore:psyurnikov`, head `Chel-ovechek:test/issue-114-ci-contract`
- **Результат:** PR слит (Merged, слил GundosCore), 2 коммита, 3 изменённых файла, +203 строки.
- **Связь с issue:** в описании PR указано `Refs #114` (ссылки на общую issue #112 в описании нет); `Closes #114` ставится во втором PR (`psyurnikov` → `main`), который открывает Станислав.

Коммиты PR:

| Назначение               | Сообщение                                     | SHA                                        |
| ------------------------ | --------------------------------------------- | ------------------------------------------ |
| Первый коммит            | `test: add CI workflow contract tests`        | `e0ee1c15338c111b988573e9786f605338ba4ef3` |
| Усиление тестов по ревью | `test: strengthen CI command contract checks` | `a6e22634d1a076022a4c7f8c8044b8879da2db6e` |

Коммит `e0ee1c1` входит в историю тега `lr8-v1` (он родитель `a6e2263`) и в `upstream/main`. В `main` моего форка тот же коммит по автору, дате и сообщению записан под SHA `4a5c0f3` (CI #38 в форке): после пересоздания на другой базе SHA изменился.

## 5. Личный технический артефакт

PR изменяет три файла:

- `tests/test_ci_contract.py` (новый): 15 тестов (`pytest --collect-only`, коммит `1a2b3aa`), 201 строка в PR (`git diff --numstat ef65162 a6e2263`), из них 133 непустых (`Measure-Object -Line` на `1a2b3aa`);
- `tests/conftest.py` (+1 строка): `"test_ci_contract": "project"` в `LAYER_BY_FILE`;
- `Dockerfile` (+1 строка): `--ignore=tests/test_ci_contract.py` во внутренней команде pytest (в стадии сборки нет файла workflow).

Всего в PR `+203` строки (`git diff --numstat ef65162 a6e2263`: Dockerfile +1, `tests/conftest.py` +1, `tests/test_ci_contract.py` +201, удалений нет). Код в `src/` не менялся. В `main` команды работа вошла коммитом `0bde04d` («test: добавить проверки контракта CI и карточку Владимира (ЛР8 и ЛР7)»).

**Что проверяют тесты** (отдельное условие — отдельный тест, чтобы по имени упавшего теста было ясно, что нарушено):

- события: `pull_request`, `push` только в `main`, `workflow_dispatch`; нет `pull_request_target`;
- `permissions: contents: read`; ровно два шага checkout, оба с `persist-credentials: false`;
- `concurrency` с `github.ref` и отменой предыдущего run;
- порядок обязательных шагов `quality`, upload артефакта (`if: always()`, `actions/upload-artifact`, `github.run_id` и `github.run_attempt` в имени, хранение 14 дней, `if-no-files-found: warn`, три пути отчётов);
- `container`: `needs: quality`, тег образа по полному `${{ github.sha }}`, без `:latest`;
- после ревью Екатерины: содержимое `run` и существенные аргументы четырёх шагов (Install dependencies, Validate data contract, Export OpenAPI, Smoke training);
- обязательные шаги проверяются без ограничения общего числа (Екатерина добавила в `container` шаг Inspect built image, PR #119).

## 6. Проверки и результаты

Все команды выполнены на коммите тега: `git switch --detach lr8-v1` (`1a2b3aa`).

| Команда                                                                         | Результат                    |
| ------------------------------------------------------------------------------- | ---------------------------- |
| `python -m ruff check .`                                                        | `All checks passed!`         |
| `python -m ruff format --check .`                                               | `86 files already formatted` |
| `python -m pytest -q --collect-only tests/test_ci_contract.py`                  | 15 tests collected           |
| `python -m pytest -q -m project tests/test_ci_contract.py tests/test_layers.py` | 16 passed                    |
| `python -m pytest -q` (полный набор)                                            | 255 passed, 1 skipped        |

На более позднем коммите `31caa62` (старт ЛР9, `main`) те же команды дали 17 passed в слое `project` и 260 passed, 5 skipped в полном наборе, 95 файлов в Ruff. Разница объясняется кодом и тестами ЛР9, поэтому для ЛР8 действительны числа на теге.

Эталон до моих изменений в базовом PR без DVC: 240 passed, 1 skipped.

## 7. Проверка чувствительности тестов (defect injection)

### 7.1. Эксперимент ревьюера

Екатерина в первом ревью проверила, ловят ли мои тесты отключение обязательной команды. В отдельной копии workflow она заменила команду шага Export OpenAPI на `echo skipped`, сохранив имя шага. Результат на первой версии тестов: 11 passed (дефект не обнаружен). Тесты проверяли только имена и порядок шагов.

Я добавил проверки содержимого `run` и аргументов четырёх шагов (коммит `a6e2263`). Повторный эксперимент Екатерины: `1 failed, 14 passed`, упал ровно `test_export_openapi_runs_required_command`. Замечание закрыто, PR одобрен.

Вывод: порядок и имена шагов не гарантируют, что шаг выполняет нужную работу. Контракт должен проверять и команды.

### 7.2. Мой контролируемый отказ: нарушение форматирования (локальный эксперимент)

Первоначально эксперимент был проведён после приёмки ЛР8 локально на коммите тега (`git switch --detach lr8-v1`, `1a2b3aa`), без коммита и push. Детали локального изменения, SHA-256, результаты Ruff и восстановления приведены ниже.

- Исходный SHA-256 `tests/test_ci_contract.py` (копия вне репозитория): `8DA945E27C6662743B215B2D47A983129CD65831B46CF27EF84C36CE43B25D8E`.
- Дефект: в `test_workflow_file_exists` (строка 30) `assert WORKFLOW_PATH.is_file()` заменено на `assert   WORKFLOW_PATH.is_file()` (два лишних пробела). `git diff --stat`: 1 файл, 1 вставка, 1 удаление.
- `python -m ruff check .`: `All checks passed!`, код выхода 0.
- `python -m ruff format --check .`: код выхода 1. Первая ошибка:

```text
unformatted: File would be reformatted
  --> tests\test_ci_contract.py:30:12
1 file would be reformatted, 85 files already formatted
```

- Исправление: `python -m ruff format tests/test_ci_contract.py` (`1 file reformatted`). SHA-256 после исправления совпал с исходным (`8DA945E2…25D8E`), `git status --short` пуст, lint и формат чисты, `pytest -q tests/test_ci_contract.py`: 15 passed.

Вывод: синтаксис и lint-правила дефект не замечают, его ловит только `ruff format --check`. В `ci.yml` этот шаг стоит до pytest (порядок защищён тестом `test_quality_steps_run_in_expected_order`), поэтому в CI такой дефект остановил бы run до запуска тестов. Как это выглядело бы на GitHub, я не проверял.

### 7.3. Мой контролируемый отказ: нарушение форматирования (проверка на GitHub Actions)

После локального эксперимента тот же тип дефекта был отдельно проверен в GitHub Actions на демонстрационной ветке `ci/lr8-format-demo` форка. Это отдельный демонстрационный PR #1 в форке, не PR #121 лабораторной работы; он закрыт без слияния.

- Красный run: [47368132358](https://github.com/Chel-ovechek/T26_MLOps/actions/runs/47368132358), job [quality](https://github.com/Chel-ovechek/T26_MLOps/actions/runs/47368132358/job/145163427647). Commit `9c43a58e329fb2bc0cf7325f32c4a06ef4ccbbc2`, событие `pull_request`, ветка `ci/lr8-format-demo`, итог `failure`.
- В job `quality` шаги Set up job, Checkout, Set up Python, Install dependencies и Lint завершились успешно; `Check formatting` завершился с `failure`. Последующие Validate data contract, Run tests, Export OpenAPI, Smoke training и Smoke Prefect flow были пропущены. Шаг Upload diagnostics завершился успешно. Job `container` был пропущен.
- Дефект находился в `tests/test_ci_workflow.py`: `def _format_demo(  x = 1 , y = 2 ): return x+y`. Это демонстрационный файл, не часть PR #121.
- Исправление: следующий commit `cee727caa3d667f54f9ad7b3d14d8a270a205793` удалил демонстрационный файл.
- Зелёный run: [47368539894](https://github.com/Chel-ovechek/T26_MLOps/actions/runs/47368539894), job [quality](https://github.com/Chel-ovechek/T26_MLOps/actions/runs/47368539894/job/145164860663). Событие `pull_request`, та же ветка `ci/lr8-format-demo`, итог `success`: все шаги `quality` и job `container` завершились успешно. Создан артефакт `ci-reports-47368539894-1` (8759 байт).

Вывод: отказ подтверждён не только локальным запуском Ruff, но и GitHub Actions: нарушение форматирования остановило quality job на соответствующем gate, а после удаления демонстрационного дефекта полный workflow завершился успешно.

Заранее записанного в issue #114 ожидания у меня нет: этот отказ выполнен после приёмки ЛР8, ожидание (красный `ruff format --check` при зелёном lint) сформулировано здесь и подтверждено выводом выше.

### 7.4. Мой контролируемый отказ: подмена команды шага (повторный локальный эксперимент)

Это моё воспроизведение эксперимента Екатерины. Проведено локально на коммите тега (`git switch --detach lr8-v1`), без коммита и push.

- Исходный SHA-256 `.github/workflows/ci.yml` (копия вне репозитория): `5F7D84506ACEBA045B94EA561A9A53D44C141608BB7586890A228A50544B5B6D`.
- Дефект (строка 52, однострочный `run` шага Export OpenAPI, имя шага сохранено):

```diff
       - name: Export OpenAPI
-        run: python scripts/export_openapi.py --output reports/openapi/ci-openapi.json
+        run: echo skipped
```

- `python -m pytest -q --tb=short tests/test_ci_contract.py`: код выхода 1, `1 failed, 14 passed`. Упал ровно один тест, остальные 14 прошли:

```text
FAILED tests/test_ci_contract.py::test_export_openapi_runs_required_command
E   AssertionError: assert 'echo skipped' == 'python scrip...-openapi.json'
tests\test_ci_contract.py:131
```

- Восстановление: `git restore .github/workflows/ci.yml`. SHA-256 после восстановления `5F7D84506ACEBA045B94EA561A9A53D44C141608BB7586890A228A50544B5B6D` (совпал с исходным), `git status --short` пуст, `pytest -q tests/test_ci_contract.py`: 15 passed. После эксперимента выполнен `git switch main`.

Вывод: порядок и имена шагов не защищают от подмены команды (так было до коммита `a6e2263`). Теперь отключение экспорта ловит конкретный тест, и по его имени сразу видно, какой gate нарушен.

## 8. Зелёные runs

| Run                                                                                 | К чему относится                                                                                                                                 | Результат                                                                         |
| ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------- |
| [`46472618094`](https://github.com/GundosCore/T26_MLOps/actions/runs/46472618094)   | `e0ee1c15338c111b988573e9786f605338ba4ef3` (первое ревью), событие `pull_request`, 30 ноября 2026 17:22 UTC                                      | зелёный, подтверждает сборку; артефакт `ci-reports-46472618094-1`                 |
| [`46596286066`](https://github.com/GundosCore/T26_MLOps/actions/runs/46596286066)   | `a6e22634d1a076022a4c7f8c8044b8879da2db6e` (повторное ревью), событие `pull_request`, 1 декабря 2026 07:11 UTC                                   | зелёный: `quality`, `container`                                                   |
| [`47368132358`](https://github.com/Chel-ovechek/T26_MLOps/actions/runs/47368132358) | Демонстрационная ветка `ci/lr8-format-demo`, commit `9c43a58e329fb2bc0cf7325f32c4a06ef4ccbbc2`, событие `pull_request`, 4 декабря 2026 15:44 UTC | красный: `quality` остановился на `Check formatting`; `container` пропущен        |
| [`47368539894`](https://github.com/Chel-ovechek/T26_MLOps/actions/runs/47368539894) | Та же демонстрационная ветка, commit `cee727caa3d667f54f9ad7b3d14d8a270a205793`, событие `pull_request`, 4 декабря 2026 15:46 UTC                | зелёный: `quality` и `container`; артефакт `ci-reports-47368539894-1` (8759 байт) |

Run 46596286066 запущен 1 декабря 2026: `quality` success за 1m10s (07:11:03–07:12:13 UTC), `container` success за 1m42s (07:12:17–07:13:59 UTC), по данным GitHub API (`/actions/runs/46596286066/jobs`).

Скачанный архив `ci-reports-46596286066-1.zip` (6530 байт), SHA-256 `FD1F4D94A1A7515BC2AB0CD6E55D267C99C3856A6C015C70DCCF57233031F792`, копия хранится локально. Артефакт получен из зелёного run `46596286066` для head commit `a6e22634d1a076022a4c7f8c8044b8879da2db6e`.

Содержимое ZIP (пути от `reports`):

- `validation/ci.json`: `passed: true`; контракт данных `2.0.0`, набор `flight-delay-training-sample`, файл `tests/fixtures/flights_sample_v1.csv`, 24 строки, все 10 проверок пройдены. SHA-256 файла данных: `d2038bfd4ba28a304e1bed26578c9bfcb556942b51694b8342a75f4f2dbf617e`. Хронологическое разбиение: train 14 строк (2026-01-05—2026-01-18), validation 5 (2026-01-19—2026-01-23), test 5 (2026-01-24—2026-01-28); `time_order_ok: true`.
- `tests/ci.xml`: `tests=256`, `failures=0`, `errors=0`, `skipped=1` (255 успешных, 1 пропущенный тест). JUnit содержит 15 testcase с `classname=tests.test_ci_contract`: `test_workflow_file_exists`, `test_workflow_has_expected_triggers`, `test_workflow_has_read_only_permissions`, `test_workflow_has_concurrency_control`, `test_checkout_steps_do_not_persist_credentials`, `test_workflow_has_expected_jobs`, `test_quality_steps_run_in_expected_order`, `test_install_dependencies_runs_required_command`, `test_validate_data_contract_runs_required_command`, `test_export_openapi_runs_required_command`, `test_smoke_training_runs_required_command`, `test_quality_job_runs_lint_and_format_checks`, `test_quality_job_runs_pytest_with_junit_report`, `test_diagnostics_are_uploaded_even_after_failure`, `test_container_job_builds_immutable_image`.
- `openapi/ci-openapi.json`: OpenAPI `3.1.0`, title `Flight Delay Predictor`, API version `0.3.0`; paths `/healthz`, `/metrics`, `/predict`, `/readyz`.

## 9. Инженерные решения и риски

**Зачем тест проверяет порядок gates.** Порядок определяет, какая диагностика появится первой: дешёвые проверки (lint, формат) блокируют run раньше дорогих (pytest, smoke training), а upload с `if: always()` обязан идти после шагов, чьи отчёты он собирает. Перестановка шагов не сделает pipeline красным, но лишит gate смысла.

**Где запускается.** Тест входит в слой `project` и выполняется в `quality` вместе с полным набором. Внутренний pytest при сборке Docker его исключает: в образе нет `.github/workflows/ci.yml`.

**Риск изменения CI-контракта.** Тест привязан к структуре `ci.yml`, поэтому законное изменение workflow может его уронить; обязательные шаги проверяются как упорядоченное подмножество, а не по общему числу. Риск проявился на практике: между `lr8-v1` и стартом ЛР9 (`31caa62`) файл `tests/test_ci_contract.py` пришлось обновить в четырёх местах (новый шаг Smoke Prefect flow в списке порядка, команда установки с `orchestration`, отдельный тест этого шага, путь `reports/prefect/ci/*.json` в загрузке диагностики; `git diff lr8-v1 main -- tests/test_ci_contract.py`). Остаточный риск, выявленный ревью: проверка только имён и порядка пропускает подмену команды, поэтому теперь проверяются и команды с аргументами. Тест читает текст workflow и не заменяет сам запуск на раннере.

**Решение по структуре тестов.** Три небольших помощника на весь файл: `load_workflow()` читает `ci.yml` через `yaml.BaseLoader` (ключ `on` остаётся строкой, булевы значения приходят строками), `normalize_command()` схлопывает пробелы в многострочных `run: >`, `find_step()` ищет шаг по имени и при отсутствии падает с `AssertionError` и именем шага. Одно условие контракта — один тест, поэтому по имени упавшего теста видно, что нарушено. Команды обязательных шагов сравниваются целиком после нормализации, а шаг с pytest проверяется по вхождению ключевых аргументов, чтобы допускать дополнительные флаги.

## 10. Диагностика и воспроизведение

```powershell
$lr8Python = '.\.venv\Scripts\python.exe'
& $lr8Python -m ruff check .
& $lr8Python -m ruff format --check .
& $lr8Python -m pytest -q -m project tests/test_ci_contract.py tests/test_layers.py
& $lr8Python -m pytest -q
```

Воспроизводить на коммите `1a2b3aa` (`git switch --detach lr8-v1`). Копии исходных файлов экспериментов (`test_ci_contract.py.orig`, `ci.yml.orig`) хранятся локально в `C:\Users\pcurn\Documents\LR8-evidence\`, в репозиторий не добавлены; зелёный ZIP артефакта хранится локально.

## 11. Использование ИИ

В ходе ЛР8 использовался Claude (Anthropic).

ИИ применялся для: разбора задания ЛР8 и контракта CI, помощи при написании и усилении тестов `test_ci_contract.py`, подготовки команд для проверок и повторных экспериментов с отказами, анализа вывода команд и ревью Екатерины, подготовки черновика этой карточки.

Самостоятельно выполнено и проверено: запуск команд в локальном окружении, коммиты и push через GitHub Desktop, чтение ревью и CI, ревью PR Никиты.

## 12. Итог

В ЛР8 добавлен набор тестов, защищающий контракт GitHub Actions. По ревью Екатерины тесты усилены: теперь они проверяют команды и аргументы обязательных шагов, и подмена экспорта OpenAPI на `echo skipped` ловится ровно одним тестом. PR #121 слит, зелёный run `46596286066`. Итоговая контрольная точка: тег `lr8-v1`, commit `1a2b3aae5aa6a1cbc9759f0e8aaa71be14fefd39`.
