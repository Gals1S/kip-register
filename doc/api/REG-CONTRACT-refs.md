REG-CONTRACT: API справочников Register (Библиотека)
Проект: KIP_Register
Дата: 04.12.2026
Назначение: карта контрактов для независимого Black-box тестирования API справочников.
Документ описывает внешнее поведение API: эндпоинты, форматы, коды ошибок.
Внутренняя реализация не описывается — тестировщик проверяет поведение через HTTP.
Справочники являются глобальной Библиотекой, не привязанной к конкретному проекту.

1. Общие сведения
Базовый префикс: `/api/refs`
Формат: JSON (`Content-Type: application/json`)
Кодировка: UTF-8
`id` — целое положительное число, присваивается сервером (1..2 147 483 647)
`<ref>` — URL-имя справочника (см. раздел 5), kebab-case, без префикса `ref_`

2. Эндпоинты
2.1. GET /api/refs — список справочников
Возвращает метаданные всех 20 справочников.
Ответ 200:
{
  "refs": [
    {
      "url": "device-type",
      "table": "ref_device_type",
      "fields": [
        {"name": "name", "kind": "str", "required": true, "max_length": 200, "ref": null}
      ],
      "unique": [["name"]]
    }
  ]
}

2.2. GET /api/refs/<ref> — список записей
Query-параметры (необязательные):
`limit` — целое, 0..10000. Ограничивает число записей.
`offset` — целое, ≥ 0. Пропускает первые N записей.
Ответ 200:
{
  "items": [{"id": 1, "name": "...", "created_by": "system", ...}],
  "total": 1
}
`total` — общее число записей (без учёта limit/offset).
Ошибки:
`limit` не целое → 400
`limit` < 0 или > 10000 → 400
`offset` не целое → 400
`offset` < 0 → 400

2.3. POST /api/refs/<ref> — создание
Тело запроса: JSON-объект с полями справочника (см. раздел 5).
Ответ 201: созданная запись целиком, включая `id`, `created_by`, `created_at`, `updated_by`, `updated_at`.
Поля аудита заполняются сервером; передавать их в теле запроса запрещено (→ 400 «Неизвестные поля»).

2.4. GET /api/refs/<ref>/<id> — одна запись
Ответ 200: запись целиком.
Ответ 404: запись не найдена.

2.5. PUT /api/refs/<ref>/<id> — обновление
Тело запроса: JSON-объект; допускается частичное обновление. Пустой объект `{}` → 400.
Ответ 200: обновлённая запись целиком. `updated_at` меняется (в том числе при no-op).

2.6. DELETE /api/refs/<ref>/<id> — удаление
Ответ 204: пустое тело.
Ответ 404: запись не найдена.
Ответ 409: запись используется другими данными (FK).

3. Формат ошибок
Все ошибки — JSON вида: `{"error": "текст ошибки", "details": {...}}`
Системные имена ограничений БД в ответах API не используются. Вместо них — стабильные коды `code` и человекочитаемый `message`.
| Код | Условие | details |
| --- | --- | --- |
| 400 | Неизвестный справочник `<ref>` | — |
| 400 | Тело запроса не JSON-объект | — |
| 400 | Неизвестное поле в теле | `fields`: полный отсортированный список |
| 400 | Отсутствует обязательное поле | `field` |
| 400 | Строка: не строка / пустая / длиннее max_length | `field` |
| 400 | Целое: не int или bool | `field` |
| 400 | Поле FK: не int или bool | `field` |
| 400 | Поле FK: запись не найдена | `field`, `ref`, `id` |
| 400 | Нарушено CHECK-ограничение | `code`: `value_error`, `message` |
| 400 | PUT без полей для обновления | — |
| 400 | limit / offset не целые, вне диапазона | `field` |
| 404 | Запись не найдена (включая `id` вне диапазона INTEGER) | — |
| 409 | Нарушено UNIQUE | `unique`: список полей, `values`: все поля группы |
| 409 | Удаление используемой записи | `code`: `in_use`, `message` |

Для ошибок FK поле `ref` в `details` всегда соответствует kebab-case URL целевого справочника (например, для `default_control_system_id` → `"control-system"`, для `device_type_id` → `"device-type"`).

4. Правила валидации
Строки: тип `str`, после `strip()` не пустая, длина ≤ `max_length`. Все строковые значения очищаются от пробелов по краям до валидации и записи.
Целые: тип `int`, не `bool`.
FK: тип `int`, не `bool`, запись с таким id существует в целевом справочнике.
NULL: передача `null` в nullable-поле допустима; в обязательное поле → 400.
Аудит: `created_by`/`updated_by` — строка, не `null`.

5. Справочники (20 штук)
| URL | Поля (обязательные / необязательные) | UNIQUE | Особое |
| --- | --- | --- | --- |
| device-type | name (str, 200) | name | — |
| manufacturer | name (str, 200) | name | — |
| device-model | name (str, 200), device_type_id (FK), manufacturer_id (FK), ip_rating_id (FK, null), ex_marking_id (FK, null), climate_rating_id (FK, null), wetted_material_id (FK, null), body_material_id (FK, null), process_connection_type_id (FK, null), process_connection_size (str, 20, null), cable_entry_type_id (FK, null), cable_entry_count (int, null) | (name, manufacturer_id) | CHECK cable_entry_count > 0 |
| electrical-implementation | name (str, 200), core_count (int) | name | CHECK core_count > 0 |
| setpoint-level | code (str, 10) | code | — |
| ip-rating | code (str, 20) | code | — |
| ex-marking | code (str, 30) | code | — |
| climate-rating | code (str, 10) | code | — |
| wetted-material | name (str, 200) | name | — |
| body-material | name (str, 200) | name | — |
| process-connection-type | name (str, 200) | name | — |
| cable-entry-type | name (str, 200) | name | — |
| unit | name (str, 50) | name | — |
| purchase-status | name (str, 100) | name | — |
| control-system | name (str, 100) | name | — |
| mounting-type | name (str, 200) | name | — |
| document-type | name (str, 100) | name | (заменяет удалённый из справочников `document`) |
| cable-mark | name (str, 200), core_count (int), core_section (float), shield (bool), armor (bool) | name | CHECK core_count > 0, core_section > 0. Поля `core_section`, `shield`, `armor` являются обязательными (не nullable). |
| cabinet-type | name (str, 200), default_control_system_id (FK, null, ref="control-system"), default_ip_rating_id (FK, null, ref="ip-rating"), default_ex_marking_id (FK, null, ref="ex-marking") | name | — |
| junction-box-type | name (str, 200), default_ip_rating_id (FK, null, ref="ip-rating"), default_ex_marking_id (FK, null, ref="ex-marking") | name | — |

(Примечание: `room` и `document` удалены из этого списка, так как перенесены на уровень проектных сущностей. Запросы к `/api/refs/room` или `/api/refs/document` возвращают 400 «Неизвестный справочник»).

6. Примеры
Успешное создание
POST /api/refs/device-type
{"name": "Датчик давления"}
→ 201
{"id": 1, "name": "Датчик давления", "created_by": "system", ...}

Дубликат
POST /api/refs/device-type
{"name": "Датчик давления"}
→ 409
{"error": "...", "details": {"unique": ["name"], "values": {"name": "Датчик давления"}}}

FK на несуществующую запись
POST /api/refs/device-model
{"name": "М", "device_type_id": 999, "manufacturer_id": 1}
→ 400
{"error": "...", "details": {"field": "device_type_id", "ref": "device-type", "id": 999}}

CHECK
POST /api/refs/electrical-implementation
{"name": "X", "core_count": 0}
→ 400
{"error": "...", "details": {"code": "value_error", "message": "Значение вне допустимого диапазона"}}

7. Что не входит в контракт
Аутентификация и авторизация (пока нет; `created_by` = `"system"`).
Интерфейс пользователя (HTML/JS).
Справочники вне списка 20.
Внутренние функции сервисного слоя.

8. Пробелы в спецификации (закрытые и открытые)
8.1. Закрытые
`total` при `limit=0`. `total` — общее число записей без учёта `limit`/`offset`.
409 UNIQUE при частичном PUT. `details` содержит `unique` и `values` с полными значениями группы (непереданные — текущие из записи).
`updated_at` при no-op PUT. Меняется при любом успешном PUT.
Поля аудита в теле запроса. Трактуются как неизвестные поля → 400.
`id` вне диапазона INTEGER. `id < 1` или `id > 2 147 483 647` → 404.
Формат дат. ISO 8601 (RFC 3339), микросекунды, смещение `+00:00` (UTC).
Системные имена ограничений. Вместо `constraint` — `code` + `message`.
Strip-нормализация строк. Все строки очищаются от пробелов по краям до валидации и записи.
Имена `ref` в ошибках FK. Всегда соответствуют kebab-case URL целевого справочника (например, `default_control_system_id` → `"control-system"`).

8.2. Открытые (приняты как есть)
Парсинг `limit`/`offset`. Принимается всё, что принимает Python `int()`.
Дефолт при отсутствии `limit`/`offset`. Возвращает все записи, `offset=0`.
Порядок записей в списке. Не гарантирован (реализация сортирует по `id`, но контракт этого не обещает).
Регистрозависимость UNIQUE. PostgreSQL UNIQUE регистрозависим.
Длина кириллицы в `max_length`. Считается в символах (`len(str)`), не в байтах.