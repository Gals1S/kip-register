REG-CONTRACT: API сигналов Register
Проект: KIP_Register
Дата: 04.12.2026
Назначение: карта контрактов для независимого Black-box тестирования API сигналов.
Документ описывает внешнее поведение API: эндпоинты, форматы, коды ошибок.
Внутренняя реализация не описывается — тестировщик проверяет поведение через HTTP.

1. Общие сведения
Формат: JSON, кодировка UTF-8
Даты — ISO 8601 (RFC 3339), микросекунды, смещение `+00:00` (UTC)
`id` — целое положительное (PostgreSQL INTEGER, 1..2 147 483 647)

2. Эндпоинты
| Метод | Путь | Назначение | Успех |
| --- | --- | --- | --- |
| GET | /api/devices/<device_id>/signals | список сигналов прибора | 200 |
| PUT | /api/signals/<signal_id> | обновление сигнала | 200 |

POST и DELETE отсутствуют: сигналы создаются и удаляются только автоматически при назначении/смене/сбросе модели прибора (`POST /api/devices/<id>/change-model`, см. `REG-CONTRACT-devices.md`). Запрос `POST /api/signals` или `DELETE /api/signals/<id>` → **405 Method Not Allowed** (маршрут не зарегистрирован для этих методов).

3. Наследование значений
Сигнал — часть прибора. Позиция (`AI1`, `AO1`, `DI1`, `DO1`…) задаётся библиотечным шаблоном модели (`ref_device_model_signal`) и на уровне прибора не меняется.

Одно поле наследуется из шаблона модели того же `position`:
`electrical_implementation_id`.

Правило:
В `signal` поле `NULL` → эффективное значение берётся из шаблона модели.
В `signal` поле заполнено → это переопределение (override).
Если и в шаблоне `NULL` → эффективное `NULL`.

Уставки (`setpoint_level_id`, `setpoint_value`) НЕ наследуются. Они являются ручным вводом инженера. `NULL` означает, что значение не заполнено.
`control_system_id` и `target_cabinet_id` НЕ наследуются. Всегда `NULL` при автосоздании, заполняются вручную через `PUT`.
`target_cabinet_id = NULL` означает, что сигнал является черновиком и не привязан к шкафу назначения для трассировки.
`control_system_id = NULL` означает, что система управления не назначена.

Ответ GET/PUT — эффективные значения в основных полях + `overrides`:
```
{
   "id": 1,
   "project_id": 5,
   "device_id": 10,
   "position": "AI1",
   "electrical_implementation_id": 3,
   "setpoint_level_id": null,
   "setpoint_value": null,
   "target_cabinet_id": null,
   "control_system_id": null,
   "overrides": ["electrical_implementation_id"],
   "created_by": "system",
   "created_at": "2026-12-01T18:00:00.123456+00:00",
   "updated_by": "system",
   "updated_at": "2026-12-01T18:00:00.123456+00:00"
 }
```

`electrical_implementation_id = 3` — эффективное (override или из шаблона).
`overrides` — список наследуемых полей, переопределённых в сигнале. Пустой — значение из шаблона (или NULL, если в шаблоне не задано).
`setpoint_level_id`, `setpoint_value`, `target_cabinet_id`, `control_system_id` в `overrides` не попадают (не наследуются).

4. GET /api/devices/<device_id>/signals
Ответ 200:
```
{"items": [ <сигнал>, ... ], "total": N}
```

`items` — список сигналов прибора, отсортированный по `position`. Каждый — полный объект сигнала с эффективными значениями + `overrides` + аудит.

Если у прибора нет модели (`ref_device_model_id = NULL`, черновик) — `items == []`, `total == 0`, код 200.
Если у модели пустой состав сигналов — `items == []`, `total == 0`, код 200.

Порядок по `position` (строковая сортировка: `AI1`, `AO1`, `DI1`…). Контракт порядок не гарантирует — см. раздел 7.2.

Ошибки:
Прибор не найден (включая `id` вне диапазона INTEGER) → 404, JSON `{"error": ...}`, без `details`.
Нецелый `device_id` в пути (`abc`, `1.5`, `-1`) — не матчится роутером → 404, JSON.

5. PUT /api/signals/<signal_id>
Тело: JSON-объект. Изменяемые поля — только пять:
`electrical_implementation_id`, `setpoint_level_id`, `setpoint_value`, `control_system_id`, `target_cabinet_id`.

`position`, `device_id` и `project_id` неизменяемы: передача в теле → 400 «Неизвестные поля» (`details.fields`).
Любые другие поля (включая поля аудита) → 400 «Неизвестные поля».

`null` в изменяемом поле:
для `electrical_implementation_id` — сброс override (эффективное = из шаблона);
для `setpoint_level_id`, `setpoint_value`, `control_system_id`, `target_cabinet_id` — NULL (не заполнено / черновик).

Значение — установить override или назначить значение.

Пустой `{}` → 400, без `details`.
`updated_at` меняется, в том числе при PUT с идентичными значениями (no-op).

Ответ 200: сигнал целиком — эффективные значения + `overrides` + аудит.

Ошибки:
Сигнал не найден → 404, JSON без `details`.
Нецелый `signal_id` в пути → 404, JSON.
Неизвестное поле (`position`, `device_id`, `project_id`, аудит и др.) → 400, `details.fields` — отсортированный список.
Отсутствует тело / не JSON-объект → 400, без `details`.
FK: не int/bool → 400, `details.field`; запись не найдена → 400, `details.field`, `ref` (kebab-case), `id`.
`setpoint_value`: не int/float/Decimal или bool → 400, `details.field`.

6. Формат ошибок
`{"error": "текст", "details": {...}}` — `details` необязателен.
Системные имена ограничений БД в ответах не используются.

| Код | Условие | details |
| --- | --- | --- |
| 400 | Тело запроса не JSON-объект | — |
| 400 | Неизвестное поле (`position`, `device_id`, `project_id`, аудит, прочее) | `fields`: полный отсортированный список |
| 400 | PUT без полей для обновления | — |
| 400 | `setpoint_value`: не int/float/Decimal или bool | `field` |
| 400 | Поле FK: не int или bool | `field` |
| 400 | Поле FK: запись не найдена | `field`, `ref` (kebab-case), `id` |
| 404 | Сигнал / прибор не найден (включая `id` вне диапазона INTEGER) | — |
| 404 | Нецелый id в пути (`abc`, `1.5`, `-1`) — не матчится роутером | — |
| 405 | `POST /api/signals` или `DELETE /api/signals/<id>` — маршрут не зарегистрирован | — |

`ref` в ошибках FK — kebab-case URL справочника или сущности: `"control-system"`, `"electrical-implementation"`, `"setpoint-level"`, `"cabinet"`.

Порядок проверок PUT: сигнал существует (404) → неизвестные поля (400 `fields`) → единый проход по изменяемым полям в порядке раздела 5 (`null` допустим, тип, FK) → пустой набор (400).

7. Пробелы в спецификации (закрытые и открытые)

7.1. Закрытые
`control_system_id` и `target_cabinet_id` nullable при автосоздании. NULL, заполняются вручную.
`position`/`device_id`/`project_id` неизменяемы. Передача в PUT → 400 unknown (`details.fields`).
Формат списка `{items, total}`. Единообразие с другими списками.
Нет модели у прибора (черновик) → `items == []`, `total == 0`, 200.
Наследование только одного поля. `electrical_implementation_id`. Уставки и шкаф не наследуются.
Формат дат. ISO 8601 UTC.
Нецелый id в пути → 404 JSON.
`POST`/`DELETE` сигналов. Маршруты не зарегистрированы → **405 Method Not Allowed** (а не 404).

7.2. Открытые (приняты как есть)
Порядок `items`. Реализация сортирует по `position` (строково); контракт порядок не гарантирует. Проверять через `set` позиций или характеризационно.
`overrides` для override, равного значению шаблона. Всё равно override (входит в `overrides`).
Порядок `overrides`. Фиксированный порядок определения полей. Проверять через `set`.
`setpoint_value` — `Decimal` в JSON. Число (`float`), не строка. Точность float, тест на точность не писать.
Шаблон для позиции не найден. Если у модели нет `ref_device_model_signal` для позиции сигнала — эффективные значения остаются NULL, `overrides` — как в сигнале. Характеризационно.