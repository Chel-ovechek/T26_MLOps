# Риски контракта API 0.3.0 (ЛР7)

| Риск | Что гарантирует контракт | Чем проверяем |
|---|---|---|
| Клиент отправляет признак будущего, например `actual_delay` | `PredictionRequest` запрещает неизвестные поля | `test_api_contract.py::test_invalid_request_is_422_with_location[future-actual-delay]` и HTTP smoke `unknown_field` |
| Строка, bool или float молча преобразуются в integer | Строгая типизация запроса, при нарушении HTTP 422 | `test_api_contract.py::test_invalid_request_is_422_with_location` и HTTP smoke `wrong_type` |
| Клиент отправляет час за пределами 0–23 | Валидация диапазона, при нарушении HTTP 422 | `test_api.py::test_predict_rejects_invalid_payload[hour-24]` и HTTP smoke `hour_out_of_range` |
| Успешный ответ меняется без обновления контракта | `PredictionResponse` задаёт поля, типы и границы. `delayed` соответствует порогу | `test_api_contract.py::test_success_response_invariants_for_every_input`, `test_openapi_contract.py::test_prediction_response_schema_is_closed_and_typed` |
| Модель отсутствует или повреждена | Без файла `/readyz` и `/predict` возвращают 503 с `not_ready`. Повреждённый файл останавливает startup | `test_api_contract.py::test_503_body_has_exact_error_schema` и `test_api_contract.py::test_corrupt_model_stops_startup` |
| Запрос нельзя найти по идентификатору | `X-Request-ID` совпадает с `request_id` в JSON ответа или ошибки | `test_api_contract.py::test_request_id_in_body_matches_header_for_200_and_422` и четыре HTTP smoke cases |
| Клиент зависит от нестабильного текста ошибки | Код ошибки и структура `details` доступны отдельно от текста сообщения | `test_api_contract.py::test_invalid_request_is_422_with_location` проверяет статус, код, расположение и тип ошибки |
| Опубликованная схема расходится с кодом | Схема хранится в Git и сравнивается с результатом `app.openapi()` | `test_openapi_snapshot.py::test_saved_openapi_matches_application`; ссылки на схемы 200, 422 и 503 проверяет `test_openapi_contract.py::test_predict_documents_responses` |

HTTP smoke проверяет четыре сценария на готовой модели. Состояние без модели, повреждённый bundle и генерацию request ID покрывают тесты API. Совместимость для разных клиентов разобрана в [таблице изменений](lr7-compatibility.md).
