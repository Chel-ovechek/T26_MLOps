# ЛР8. Карточка доказательств Екатерины Головатенко

Головатенко Екатерина Васильевна, Т.МО41, команда № 1, GitHub `ekaterinagolowatenko`.

## Задача и версия

В ЛР7 проверяла HTTP-контракт и экспорт OpenAPI. Роль в ЛР8 — проверка происхождения Docker-образа. Критерий приёмки: по журналу CI можно связать checkout, полный тег собранного образа и результат inspect. В job `container` добавлен шаг `Inspect built image`. [Задача #115](https://github.com/GundosCore/T26_MLOps/issues/115) · [PR #119](https://github.com/GundosCore/T26_MLOps/pull/119)

База — `ef65162434db8a596a51bed177b0f529308b5f82`. Проверенный личный HEAD — `7ed9cddcb257ebe89a46659d9e85ee805a895d72`. Итоговая командная версия — тег `lr8-v1`, коммит `1a2b3aae5aa6a1cbc9759f0e8aaa71be14fefd39`. [Командный отчёт приёмки](https://github.com/GundosCore/T26_MLOps/blob/lr8-v1/docs/ci/lr8-acceptance.md)

## Контролируемый отказ

До внесения дефекта в issue записан прогноз: quality публикует архив, сборка падает на шаге Build immutable image tag, inspect пропускается. [Прогноз](https://github.com/GundosCore/T26_MLOps/issues/115#issuecomment-7281177093)

Коммит `cfe275e0cfded0979d67b374d21134d3303198f5` добавил в runtime перед USER строку `COPY lr8-missing-image-source.txt /tmp/`. В build context такого файла нет. Локально 12 тестов контейнерного контракта прошли, а Docker вернул код 1. В CI проверялся merge SHA `2e21039c7c1145fb99eae3bd29c9b62c3e294849`. Quality прошёл и сохранил `ci-reports-46437738541-1`. Первый полезный сигнал BuildKit — `"/lr8-missing-image-source.txt": not found`. Шаг сборки завершился с кодом 1, inspect пропущен. [Красный run 46437738541](https://github.com/GundosCore/T26_MLOps/actions/runs/46437738541)

## Исправление и происхождение образа

Коммит `7ed9cdd` удалил ошибочную строку COPY. Оба job прошли. GitHub проверил слияние HEAD с базовой веткой. Полный SHA этого слияния совпал с тегом в обеих командах. [Зелёный run 46438210892](https://github.com/GundosCore/T26_MLOps/actions/runs/46438210892)

```text
docker build --tag mlops-flight-delay:843a3b98397f8960758d1b34d83e0fe2f5ca98ad .
docker image inspect --format '{{.Id}}' mlops-flight-delay:843a3b98397f8960758d1b34d83e0fe2f5ca98ad
sha256:d54d5c2444e02c7f8624849b998a38d0bd5d51e01775e154a8715da7eb3e811b
```

Git SHA идентифицирует проверенную версию исходников, Docker-тег задаёт имя для обращения к образу, image ID идентифицирует фактический результат сборки. Локальный образ `mlops-flight-delay:lr8-115-local` дал `sha256:0de2bc199e1539e77503c5c97d6270df57cc2fa0645b005cdd95606a24cd0543`.

## Диагностический архив и решение

ZIP `ci-reports-46438210892-1` скачан в период хранения (14 дней). Проверена целостность архива и содержимое трёх файлов:

- `validation/ci.json` — 24 строки, версия контракта данных 2.0.0, passed=true.
- `tests/ci.xml` — 241 тест, 1 пропуск, 0 ошибок и падений.
- `openapi/ci-openapi.json` — версия API 0.3.0.

Локально Ruff прошёл, формат проверен для 78 файлов, pytest дал 240 passed и 1 skipped. Зависимость `needs: quality` разрешает ресурсоёмкую сборку только после проверки кода, данных и тестов. При параллельном запуске сборка могла бы расходовать ресурсы на заведомо отклонённую версию. Риск подмены образа по повторно использованному тегу снижен применением полного SHA и записью фактического ID в лог.

ИИ-помощник OpenAI подготовил изменение workflow, выполнил эксперимент и сверил логи и ZIP. Самостоятельное повторение этих команд студенткой отдельно не зафиксировано.
