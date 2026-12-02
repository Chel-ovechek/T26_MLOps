# Защита `main` и проверка блокировки слияния

ЛР8. Личная задача [#113](https://github.com/GundosCore/T26_MLOps/issues/113), командная задача [#112](https://github.com/GundosCore/T26_MLOps/issues/112). Подготовительный CI принят в [PR #117](https://github.com/GundosCore/T26_MLOps/pull/117). Первый запуск после слияния прошёл на [`ef65162`](https://github.com/GundosCore/T26_MLOps/commit/ef65162434db8a596a51bed177b0f529308b5f82). [Запуск `push` в `main`](https://github.com/GundosCore/T26_MLOps/actions/runs/46422475661)

## Правила ветки

- Правило `Protect main` активно и применяется к `main`.
- Изменения принимаются через pull request. Нужно одно одобрение, последнее обновление должен одобрить другой участник, все обсуждения должны быть разрешены.
- GitHub Actions публикует два обязательных check. `quality` проверяет код, данные и API, а `container` собирает образ после успешного `quality`.
- Действующий ruleset запрещает force push и удаление `main`. Административный обход предусмотрен для экстренных случаев. В учебном эксперименте применяются обычные правила слияния.

## Контролируемый отказ

В отдельной ветке результат `ping()` временно меняется с `pong` на `lr8-broken`. Ожидаемый первый отказ — `tests/test_smoke.py::test_ping` на шаге `Run tests` в `quality`.

Диагностика сохраняется в JUnit, поскольку шаг загрузки выполняется с `if: always()`. Пока `quality` красный, GitHub блокирует обычное слияние PR в `main`, а `container` пропускается. Для исправления `ping()` снова возвращает `pong`. Проверяем, что оба check проходят на исправленном коммите.

## Результат эксперимента

- На `ef65162` успешно прошли `quality` и `container` при [push в `main`](https://github.com/GundosCore/T26_MLOps/actions/runs/46422475661) и при [ручном запуске на `main`](https://github.com/GundosCore/T26_MLOps/actions/runs/46424416526).
- [PR #118](https://github.com/GundosCore/T26_MLOps/pull/118), [коммит с дефектом `ca14714`](https://github.com/GundosCore/T26_MLOps/pull/118/commits/ca14714ef5cc19c04b05e4ebf1370ac5b2fe4fd0). Runner проверял merge-коммит `3e29d80ab7ef888ba4ccc1ed37146b92a02c2865`.
- [Красный запуск `46425501511`](https://github.com/GundosCore/T26_MLOps/actions/runs/46425501511). На шаге [Run tests](https://github.com/GundosCore/T26_MLOps/actions/runs/46425501511/job/141871278308#step:8:58) упал `tests/test_smoke.py::test_ping` с кодом `1`. Тест получил `lr8-broken` при ожидаемом `pong`. Итог pytest — `1 failed, 239 passed, 1 skipped`. Job `container` пропущен.
- В [архиве `ci-reports-46425501511-1`](https://github.com/GundosCore/T26_MLOps/actions/runs/46425501511/artifacts/15381425832) валидация данных зелёная, JUnit содержит одно падение `test_ping`. В интерфейсе PR обе проверки помечены `Required`. GitHub показал `1 failing, 1 skipped checks` и `Merging is blocked`. Кнопка обычного слияния была недоступна, обход не выбран, ревью на тот момент ожидалось.
- Исправление возвращает результат `pong`. Ссылка на успешный запуск после исправления добавляется в описание PR.
