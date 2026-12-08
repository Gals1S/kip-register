REG-CONTRACT: API приборов Register
Проект: KIP_Register
Дата: 08.12.2026
Назначение: карта контрактов для независимого Black-box тестирования API приборов.
Документ описывает внешнее поведение API: эндпоинты, форматы, коды ошибок.
Внутренняя реализация не описывается — тестировщик проверяет поведение через HTTP.

1. Общие сведения

Базовый префикс: `/api/devices`
Формат: JSON, кодировка UTF-8
Даты — ISO 8601 (RFC 3339), микросекунды, смещение `+00:00` (UTC)
`id` — целое положительное (PostgreSQL INTEGER, 1..2 147 483 647)

2. Эндпоинты

| Метод | Путь | Назначение | Успех |
| --- | --- | --- | --- |
| GET | /api/devices | список ( ?limit=&offset= ) | 200 |
| POST | /api/devices | создание | 201 |
| GET | /api/devices/<id> | один прибор | 200 |
| PUT | /api/devices/<id> | обновление (частичное) | 200 |
| DELETE | /api/devices/<id> | удаление | 204 |
| GET | /api/devices/<id>/model-preview | превью смены модели | 200 |
| POST | /api/devices/<id>/change-model | применение смены модели | 200 |
| GET | /api/devices/<id>/signals | сигналы прибора (см. REG-CONTRACT-signals.md) | 200 |

2.1. GET /api/devices — список приборов

Query-параметры (необязательные):
`limit` — целое, 0..10000. Ограничивает число записей.
`offset` — целое, ≥ 0. Пропускает первые N записей.

Дефолты: нет `limit` — все записи (без ограничения); нет `offset` — 0.

Ответ 200:
```
{
   "items": [
     {
       "id": 1,
       "project_id": 5,
       "tag": "PT-101",
       "ref_device_model_id": 10,
       "ip_rating_id": 7,
       "overrides": ["ip_rating_id"],
       "created_by": "system",
       "created_at": "2026-12-01T18:00:00.123456+00:00",
       "updated_by": "system",
       "updated_at": "2026-12-01T18:00:00.123456+00:00",
       ...
     }
   ],
   "total": 1
 }
```

Каждый элемент `items` — полный объект прибора: все поля раздела 7 + `overrides` + аудит; эффективные значения наследуемых полей вычислены (если модель назначена).

`total` — общее число приборов, `COUNT(*)` по всей таблице. Не зависит от `limit`/`offset` (при `limit=0` — полное число).

Порядок `items` — по возрастанию `id` (реализация). Контракт порядок не гарантирует — см. раздел 9.2.

Пустая таблица: `items == []`, `total == 0`, код 200.

Неизвестные query-параметры (`?tag=...`) игнорируются — см. раздел 9.2.

Ошибки:
`limit` не целое, < 0 или > 10000 → 400
`offset` не целое или < 0 → 400

3. Наследование значений (ключевая особенность)

Прибор ссылается на библиотечную модель прибора (`ref_device_model`). Девять полей наследуются:
`ip_rating_id`, `ex_marking_id`, `climate_rating_id`, `wetted_material_id`, `body_material_id`, `process_connection_type_id`, `process_connection_size`, `cable_entry_type_id`, `cable_entry_count`.

Правило:
В `device` поле `NULL` → эффективное значение берётся из модели.
В `device` поле заполнено → это переопределение (override).
Если и в модели `NULL` → эффективное `NULL`.
Если `ref_device_model_id = NULL` (черновик) — наследовать неоткуда; эффективные значения = `NULL` у непереопределённых полей.

Ответ GET/POST/PUT — эффективные значения в основных полях + список `overrides`:
```
{
  "id": 1,
  "project_id": 5,
  "tag": "PT-101",
  "ref_device_model_id": 10,
  "ip_rating_id": 7,
  "overrides": ["ip_rating_id"],
  ...
}
```

`ip_rating_id = 7` — эффективное значение (override или из модели).
`overrides` — список наследуемых полей, переопределённых в приборе. Поле из модели (без override) в список не входит. Пустой список — все из модели (или все NULL при черновике).

Непереопределённое поле с `NULL` и в модели — `null` в ответе, в `overrides` нет.

Поля уровня 3 не наследуются (в `overrides` никогда не попадают): `range_min`, `range_max`, `range_unit_id`, `process_medium`, `design_pressure`, `design_pressure_unit_id`, `design_temperature`, `design_temperature_unit_id`, `operating_pressure`, `operating_pressure_unit_id`, `operating_temperature`, `operating_temperature_unit_id`, `process_range_min`, `process_range_max`, `process_range_unit_id`, `purchase_status_id`, `purchase_basis`, `room_id`, `mounting_type_id`, `mounting_drawing_ref`.

4. Создание (POST)

Тело: JSON-объект. Обязательные: `project_id`, `tag`. Остальные — необязательные, включая `ref_device_model_id`.

`ref_device_model_id` не передан или `null` → прибор-черновик (CORE-ADR-014), сигналы не создаются.
`ref_device_model_id` задан → сигналы создаются автоматически по шаблону `ref_device_model_signal` этой модели; `control_system_id = NULL`, `target_cabinet_id = NULL`, уставки (`setpoint_level_id`, `setpoint_value`) = `NULL`.

Наследуемое поле: не передано или `null` → наследовать (override не создаётся).
Наследуемое поле: значение → override.
Поле уровня 3: не передано или `null` → пусто.

Поля аудита в теле → 400 «Неизвестные поля».

Ответ 201: эффективные значения + `overrides`.

5. Обновление (PUT)

Частичное: переданы только изменяемые поля. Пустой `{}` → 400.

Наследуемое поле: не передано → не трогать (override как был).
Наследуемое поле: значение → установить override.
Наследуемое поле: `null` → сбросить override (эффективное = из модели).
Поле уровня 3: `null` → пусто.
`tag`: `null` → 400.

Смена `ref_device_model_id` (CORE-ADR-014, CORE-TASK-009, CORE-TASK-010):
Смена модели через `PUT` строго ограничена:
- Разрешено первичное назначение модели (из `null` в непустое значение). Сигналы создаются автоматически по шаблону.
- Разрешён сброс модели в черновик (из непустого значения в `null`). Сигналы удаляются (согласно §7.3 `REG-ARCH-db.md`).
- **Запрещена** смена модели с одной непустой на другую непустую через `PUT` (возврат 400, `details.field = "ref_device_model_id"`). Для смены модели необходимо использовать эндпоинты `model-preview` и `change-model` (раздел 6).

`reset_fields` в PUT не поддерживается. Сброс полей сигналов доступен только через `POST /api/devices/<id>/change-model`.

Ответ 200: эффективные значения + `overrides`. `updated_at` меняется, в том числе при PUT с идентичными значениями (no-op).

6. Управление сменой модели

6.1. GET /api/devices/<id>/model-preview — превью изменений

Query-параметры:
`new_model_id` — целое или `null` (обязательный). Если `null` — сброс модели в черновик.

Ответ 200:
```
{
  "to_delete": ["DI1", "DI2"],
  "to_create": ["AI3"],
  "to_keep": ["AI1", "AI2"]
}
```

`to_delete` — позиции сигналов, отсутствующие в новом шаблоне (будут удалены).
`to_create` — позиции сигналов, присутствующие в новом шаблоне, но отсутствующие у прибора (будут созданы).
`to_keep` — позиции сигналов, присутствующие и в текущем приборе, и в новом шаблоне (будут сохранены, id не меняется).

Ошибки:
- `new_model_id` отсутствует → 400, `details.field = "new_model_id"`
- `new_model_id` не целое и не `null` (bool, float, строка) → 400, `details.field = "new_model_id"`
- Прибор не найден → 404
- `new_model_id` задан, но модель не найдена → 400, `details.field = "new_model_id"`, `details.ref = "device-model"`, `details.id`

6.2. POST /api/devices/<id>/change-model — применение изменений

Тело:
```
{
  "new_model_id": 10,
  "reset_fields": ["electrical_implementation_id", "setpoint_level_id"]
}
```

`new_model_id` — целое или `null` (обязательный). Если `null` — сброс модели в черновик, все сигналы удаляются.
*Примечание (REG-GAP-001, 08.12.2026):* обязательное поле тела запроса — именно `new_model_id`. Иные имена (`ref_device_model_id`, `model_id` и т. п.) не распознаются как это поле; при их передаче вместо `new_model_id` возвращается 400, `details.field = "new_model_id"` (обязательное поле отсутствует).

`reset_fields` — массив строк (необязательный). Список полей сигнала, которые нужно сбросить к значениям из нового шаблона (или в `NULL`, если в шаблоне их нет).

Допустимые значения `reset_fields`:
- `electrical_implementation_id` — сброс к значению из шаблона модели (или `NULL`)
- `setpoint_level_id` — сброс в `NULL` (уставки не наследуются)
- `setpoint_value` — сброс в `NULL` (уставки не наследуются)
- `control_system_id` — сброс в `NULL`

Поведение:
- Удаляются сигналы из `to_delete` (позиции, отсутствующие в новом шаблоне).
- Для сигналов из `to_keep`: если поле указано в `reset_fields`, оно сбрасывается к значению из нового шаблона (или в `NULL`).
- Создаются сигналы из `to_create` со значениями из нового шаблона (`electrical_implementation_id` из шаблона, остальные поля = `NULL`).
- Обновляется `ref_device_model_id` прибора.

Ответ 200: эффективные значения прибора + `overrides`.

Ошибки:
- Тело не JSON-объект → 400, без `details`
- `new_model_id` отсутствует → 400, `details.field = "new_model_id"`
- `new_model_id` не целое и не `null` (bool, float, строка) → 400, `details.field = "new_model_id"`
- `reset_fields` отсутствует → трактуется как `[]` (OK)
- `reset_fields: null` → трактуется как `[]` (OK)
- `reset_fields` не массив (строка, число, объект) → 400, `details.field = "reset_fields"`
- Недопустимые значения в `reset_fields` → 400, `details.field = "reset_fields"`
- `reset_fields` с дубликатами → OK (идемпотентно, дубликаты убираются)
- `new_model_id: null` + непустой `reset_fields` → `reset_fields` игнорируется (сигналы удаляются, 200)
- Прибор не найден → 404
- `new_model_id` задан, но модель не найдена → 400, `details.field = "new_model_id"`, `details.ref = "device-model"`, `details.id`

7. Формат ошибок

`{"error": "текст", "details": {...}}` — `details` необязателен.

Системные имена ограничений БД (`ck_...`, `fk_...`, `uq_...`, `pk_...`) в ответах API не используются (CORE-TASK-005, П.2). Вместо них — стабильные коды `code` и человекочитаемый `message`.

| Код | Условие | details |
| --- | --- | --- |
| 400 | Тело запроса не JSON-объект (см. пояснение ниже) | — |
| 400 | Неизвестное поле | `fields`: полный отсортированный список |
| 400 | Отсутствует обязательное поле (POST — `project_id`, `tag`) | `field` |
| 400 | `null` в обязательном (`tag`) | `field` |
| 400 | Строка: не строка / пустая / длиннее max_length | `field` |
| 400 | Целое: не int или bool | `field` |
| 400 | Число (numeric): не int/float/Decimal или bool | `field` |
| 400 | Поле FK: не int или bool | `field` |
| 400 | Поле FK: запись не найдена (включая `ref_device_model_id`) | `field`, `ref` (kebab-case), `id` |
| 400 | CHECK `range_max >= range_min` | `code: range_error`, `message` |
| 400 | PUT без полей | — |
| 400 | limit / offset не целые или вне диапазона | `field` |
| 404 | Прибор не найден (включая `id` вне диапазона INTEGER) | — |
| 404 | Нецелый id в пути (`abc`, `1.5`, `-1`, `1e3`, `%205`) — не матчится роутером; тело JSON, текст `error` стандартный | — |
| 409 | Дубликат `(project_id, tag)` — штатная проверка | `unique: ["project_id", "tag"]`, `values: {"project_id": ..., "tag": ...}` |
| 409 | Дубликат `(project_id, tag)` — race-ветка (гонка) | `unique: ["project_id", "tag"]`, `values: {"project_id": ..., "tag": ...}` |

Что считается «не JSON-объектом»: синтаксически невалидный JSON; пустое тело; `Content-Type` не `application/json` (включая отсутствующий); JSON-скаляр (`null`, число, строка, bool); JSON-массив. Во всех случаях — 400, `{"error": ...}` без `details`, `Content-Type: application/json`. 415 не возвращается.

Уникальность `(project_id, tag)` — в рамках проекта. Два прибора с одинаковым `tag` в разных проектах → 201. Два прибора с одинаковым `tag` в одном проекте → 409.

`tag` освобождается после DELETE. Физическое удаление, не soft-delete: создать `PT-1` → DELETE → снова создать `PT-1` → 201.

Нормализация и UNIQUE `tag`: `tag` очищается от пробелов по краям (`strip`) до проверки уникальности. `details.values.tag` в 409 — нормализованное значение (`" PT-1 "` → `"PT-1"`). PUT, после которого `tag` совпадает с текущим значением записи (с учётом strip), не даёт 409 (200, no-op по данным).

CHECK `range_max >= range_min` применяется к итоговой строке БД после INSERT/UPDATE, не к отдельным переданным полям. Если любое из полей `NULL` — CHECK проходит (SQL UNKNOWN). Поэтому POST с одним полем (или с `null`) → 201; PUT, после которого итоговая строка противоречива (например, `range_min=5` при `range_max=4`), → 400, `code: range_error`.

Значения `code`:

| code | Когда | Пример |
| --- | --- | --- |
| range_error | CHECK `range_max >= range_min` | range_min=5, range_max=4 |
| value_error | прочие CHECK | — |
| in_use | FK при удалении | прибор используется (адрес сегмента) |
| reference_error | FK при вставке/обновлении (race) | ссылка на несуществующее |
| duplicate_id | PK (race) | id уже существует |
| integrity_error | неизвестное ограничение | — |

`ref` в ошибках FK — kebab-case, как у справочников: `"device-model"` для `ref_device_model_id`, `"ip-rating"` для `ip_rating_id` и т.д. (CORE-TASK-005, П.3).

Порядок проверок POST:
1. Неизвестные поля → 400 (`details.fields`).
2. Единый проход по полям в порядке раздела 7: missing, `null` в обязательном, тип/длина, FK. Первое нарушение останавливает. Порядок ключей в JSON-теле не влияет.
3. UNIQUE `(project_id, tag)` → 409.

Порядок проверок PUT (строгий):
1. Прибор существует → 404.
2. Неизвестные поля → 400 (`details.fields`).
3. Единый проход по переданным полям в порядке раздела 7: `null` в обязательном, тип/длина, FK. Первое нарушение останавливает.
4. Пустой набор изменяемых полей → 400. «PUT без полей» (без `details`) — только для буквально пустого `{}`: если переданы только неизвестные поля (включая поля аудита), срабатывает п.2 → 400, `details.fields`.
5. UNIQUE `(project_id, tag)` → 409.

Внутри блока FK проверки идут в порядке полей контракта (раздел 7); сообщается только первый нарушенный FK (`details.field`, `ref`, `id`).

8. Поля прибора

| Поле | Тип | Обязательное | max_length | Наследуемое |
| --- | --- | --- | --- | --- |
| project_id | FK project | да | — | нет |
| tag | str | да | 50 | нет |
| ref_device_model_id | FK device-model | нет (nullable, черновик) | — | нет |
| ip_rating_id | FK ip-rating | нет | — | да |
| ex_marking_id | FK ex-marking | нет | — | да |
| climate_rating_id | FK climate-rating | нет | — | да |
| wetted_material_id | FK wetted-material | нет | — | да |
| body_material_id | FK body-material | нет | — | да |
| process_connection_type_id | FK process-connection-type | нет | — | да |
| process_connection_size | str | нет | 20 | да |
| cable_entry_type_id | FK cable-entry-type | нет | — | да |
| cable_entry_count | int | нет | — | да |
| range_min | numeric | нет | — | нет |
| range_max | numeric | нет | — | нет |
| range_unit_id | FK unit | нет | — | нет |
| process_medium | str | нет | 50 | нет |
| design_pressure | numeric | нет | — | нет |
| design_pressure_unit_id | FK unit | нет | — | нет |
| design_temperature | numeric | нет | — | нет |
| design_temperature_unit_id | FK unit | нет | — | нет |
| operating_pressure | numeric | нет | — | нет |
| operating_pressure_unit_id | FK unit | нет | — | нет |
| operating_temperature | numeric | нет | — | нет |
| operating_temperature_unit_id | FK unit | нет | — | нет |
| process_range_min | numeric | нет | — | нет |
| process_range_max | numeric | нет | — | нет |
| process_range_unit_id | FK unit | нет | — | нет |
| purchase_status_id | FK purchase-status | нет | — | нет |
| purchase_basis | str | нет | 500 | нет |
| room_id | FK room | нет | — | нет |
| mounting_type_id | FK mounting-type | нет | — | нет |
| mounting_drawing_ref | str | нет | 500 | нет |
| created_by, created_at, updated_by, updated_at | аудит | — | — | — |

9. Правила валидации

Строки: тип `str`, после `strip()` не пустая, длина ≤ `max_length`. Все строковые значения очищаются от пробелов по краям до валидации и записи: `" X "` → `"X"`; `" "` → 400. Для наследуемого `process_connection_size` override пустой строкой невозможен; сброс — только через `null`.

Целые: `int`, не `bool`.

Numeric: `int`, `float` или `Decimal`, не `bool`. Отдаётся как JSON-число.

FK: `int`, не `bool`, запись существует.

NULL: nullable — допустим (включая `ref_device_model_id`); обязательное (`project_id`, `tag`) — 400, `details.field`.

Аудит: `created_by`/`updated_by` — строка, не `null` (текущее значение `"system"` — заглушка, характеризационно); `created_at` = `updated_at` при создании; ISO 8601 UTC.

10. Пробелы в спецификации (закрытые и открытые)

10.1. Закрытые

- Формат `created_at`/`updated_at`. ISO 8601, UTC (`+00:00`), микросекунды (6 цифр не гарантированы при `μs == 0`).
- Strip-нормализация. Все строки очищаются до валидации и записи (CORE-TASK-005, П.1).
- Системные имена ограничений в API. `code` + `message` вместо `constraint` (CORE-TASK-005, П.2).
- `ref` для `ref_device_model_id`. `"device-model"` (kebab-case) (CORE-TASK-005, П.3).
- Race-ветка 409. Формат `unique` + `values`, как штатная проверка (CORE-TASK-005, П.4).
- Состав `items` списка. Полный объект прибора + `overrides` + аудит; `total` — `COUNT(*)`.
- Область уникальности `(project_id, tag)`. В рамках проекта.
- `tag` после DELETE. Освобождается (физическое удаление).
- Порядок проверок и выбор поля при нескольких нарушениях. Неизвестные поля — предварительный проход; далее единый проход по полям раздела 8; внутри FK — порядок полей контракта.
- Что считается «не JSON-объектом». Все 5 случаев → 400 JSON без `details`, 415 не возвращается.
- Нормализация `tag` в UNIQUE 409. `strip` до проверки; `values.tag` — нормализованное; PUT на свой (после strip) `tag` → 200.
- CHECK применяется к итоговой строке БД. POST с одним полем → 201; PUT, делающий строку противоречивой → 400 `range_error`.
- Аудит `created_by`/`updated_by`. Строго «строка, не null»; `"system"` — характеризационно.
- Порядок PUT. Неизвестные поля раньше «пустого набора»; «PUT без полей» — только для буквально `{}`.
- `ref_device_model_id` nullable (CORE-ADR-014). POST без модели → 201, черновик; назначение/смена модели через `change-model` → синхронизация сигналов по позиции; сброс в NULL через `change-model` → удаление сигналов.
- DELETE прибора с сигналами. CASCADE: сигналы, история переопределений, связи `device_document`/`segment_signal` удаляются; адреса сегмента (NO ACTION) блокируют удаление прибора (409 `in_use`).
- Смена модели через `change-model`. Сверка по позиции: совпавшие сохраняются (id не меняется), отсутствующие в новом шаблоне удаляются, новые создаются. Инженер может указать `reset_fields` для сброса полей у сохранённых сигналов.
- Уставки не наследуются. `setpoint_level_id` и `setpoint_value` всегда `NULL` при создании сигнала, заполняются вручную. При `reset_fields` сбрасываются в `NULL`.
- PUT со сбросом модели в NULL. `PUT /api/devices/<id>` с `ref_device_model_id: null` удаляет все сигналы прибора (согласно §7.3 `REG-ARCH-db.md`). `reset_fields` в PUT не поддерживается.
- PUT с непустым `ref_device_model_id`. Сигналы не пересоздаются автоматически (защита от случайной потери данных). Для синхронизации сигналов необходим явный вызов `POST /api/devices/<id>/change-model`.
- Валидация `new_model_id` в `model-preview` и `change-model`. Отсутствие → 400 `details.field = "new_model_id"`; не целое и не `null` (bool/float/строка) → 400 `details.field = "new_model_id"`; несуществующая модель → 400 `details.field`, `details.ref`, `details.id`.
- Валидация `reset_fields` в `change-model`. Отсутствие или `null` → трактуется как `[]`; не массив → 400 `details.field = "reset_fields"`; недопустимые строки → 400 `details.field = "reset_fields"`; дубликаты → OK (идемпотентно).
- `new_model_id: null` + непустой `reset_fields` в `change-model`. `reset_fields` игнорируется (сигналы удаляются, 200).

10.2. Открытые (приняты как есть)

- Формат `Decimal` в JSON. Numeric-поля — JSON-число (`1.6`), точность float. Тест на точность не писать.
- Порядок `overrides`. Фиксированный порядок определения полей (не алфавитный). Проверять через `set`.
- `overrides` для override, равного значению модели. Всё равно override (входит в `overrides`).
- Смена `ref_device_model_id` на несуществующий → 400 (`field`, `ref`, `id`).
- Сигналы при смене модели синхронизируются по позиции через `change-model`; PUT не пересоздаёт сигналы автоматически.
- История переопределений (`device_override_history`) — отдельная задача; «отслеживаемо» — `updated_by`/`updated_at`.
- `device_document` CASCADE при DELETE — связь удаляется вместе с прибором или документом.
- Микросекунды ISO 8601 — 6 цифр не гарантированы.
- `updated_at > old` при PUT — только `!=`, монотонность не гарантирована.
- `created_at == updated_at` при POST — характеризационный.
- `created_by`/`updated_by == "system"` — заглушка; строгий только «строка, не null».
- `NaN`/`Infinity` в numeric — не зафиксировано, не тестируется.
- `cable_entry_count < 0` — диапазон не задан, CHECK нет.
- Порядок CHECK относительно тип-валидации — тип раньше; характеризационный.
- Регистр полей (`Tag`) — не нормализуется, unknown; характеризационный.
- DELETE с query/телом — игнорируется; характеризационный.
- Неизвестные query-параметры — игнорируются; характеризационный.
- Порядок `items` в списке. Реализация сортирует по `id`, контракт не гарантирует.
- Парсинг `limit`/`offset` — как в `REG-CONTRACT-refs.md`, раздел 8.2 п.1.
- Дефолт при отсутствии `limit`/`offset` — все записи, `offset=0`; характеризационный.
- `reset_fields` в `change-model`. Допустимые значения: `electrical_implementation_id`, `setpoint_level_id`, `setpoint_value`, `control_system_id`. Недопустимые → 400.
- `model-preview` с `new_model_id=null`. Возвращает все текущие позиции в `to_delete`, пустые `to_create` и `to_keep`.