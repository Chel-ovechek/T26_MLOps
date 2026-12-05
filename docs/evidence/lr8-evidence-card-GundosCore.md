# ЛР8. Индивидуальная карточка Соловцова Станислава Алексеевича

Группа Т.МО41, команда № 1. GitHub: `GundosCore`.

## Командная версия и роль

Тег [`lr8-v1`](https://github.com/GundosCore/T26_MLOps/releases/tag/lr8-v1) указывает на `1a2b3aae5aa6a1cbc9759f0e8aaa71be14fefd39`.

В ЛР7 я отвечал за контракт HTTP API и приёмку. В ЛР8 подготовил базовый CI в [#117](https://github.com/GundosCore/T26_MLOps/pull/117) и проверил защиту `main` в [#118](https://github.com/GundosCore/T26_MLOps/pull/118). Общая задача — [#112](https://github.com/GundosCore/T26_MLOps/issues/112), личная — [#113](https://github.com/GundosCore/T26_MLOps/issues/113). Мой артефакт — [отчёт о защите ветки](https://github.com/GundosCore/T26_MLOps/blob/lr8-v1/docs/ci/lr8-main-rules.md). Критерий приёмки личной задачи — показать, что красная обязательная проверка блокирует обычное слияние. [Ревью Никиты в #118](https://github.com/GundosCore/T26_MLOps/pull/118#pullrequestreview-6114618818).

## Эксперимент и исправление

Ожидал, что замена результата `ping()` вызовет отказ `tests/test_smoke.py::test_ping` на шаге `Run tests`. В [красном run 46425501511](https://github.com/GundosCore/T26_MLOps/actions/runs/46425501511) HEAD ветки — `ca14714ef5cc19c04b05e4ebf1370ac5b2fe4fd0`, SHA checkout — `3e29d80ab7ef888ba4ccc1ed37146b92a02c2865`. Pytest завершился с кодом 1. Тест получил `lr8-broken` при ожидаемом `pong`. Job `container` был пропущен. GitHub показал красный required check и `Merging is blocked`. Административный обход в эксперименте не применялся.

[Отдельный коммит `379ded3a377cb909393a2a29b5527b16762881aa`](https://github.com/GundosCore/T26_MLOps/pull/118/commits/379ded3a377cb909393a2a29b5527b16762881aa) вернул `pong`. В [зелёном run 46428195966](https://github.com/GundosCore/T26_MLOps/actions/runs/46428195966) прошли `quality` и `container`.

## Артефакты и проверка

GitHub хранит архивы 14 дней. В [архиве второй попытки красного run `ci-reports-46425501511-2`](https://github.com/GundosCore/T26_MLOps/actions/runs/46425501511/artifacts/15381393562) `validation/ci.json` содержит `passed: true`, а `tests/ci.xml` фиксирует единственное падение `test_ping`. В [архиве успешного прогона `ci-reports-46428195966-1`](https://github.com/GundosCore/T26_MLOps/actions/runs/46428195966/artifacts/15384350599) есть `validation/ci.json`, `tests/ci.xml` и `openapi/ci-openapi.json`. В JUnit 240 успешных тестов и один пропуск.

## Инженерное решение и риск

Сделал обязательными `quality` и `container`. Можно было договориться о локальных проверках, но обязательные проверки привязаны к проверяемому коммиту PR и позволяют GitHub остановить обычное слияние при отказе. Сборка ждёт `quality`, чтобы ошибка кода или данных обнаружилась до Docker build. Если обход защиты использовать для обычных слияний, в `main` может попасть коммит без проверок. Обход сохранён для экстренных случаев. В учебной работе я дожидался обязательных проверок и ревью.

## Использование ИИ

Codex помог с черновиками workflow и отчёта. Я сам прогнал локальные проверки, настроил правила в GitHub и проверил блокировку в #118.
