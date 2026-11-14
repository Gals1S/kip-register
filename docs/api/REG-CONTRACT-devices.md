# REG-CONTRACT: API приборов Register

**Проект:** KIP_Register
**Версия контракта Core:** KIP_Core v1.1
**Дата:** 14.11.2026
**Задание:** `CORE-TASK-004-devices-crud.md`
**Назначение:** карта контрактов для независимого Black-box тестирования API приборов.

> Документ описывает внешнее поведение API: эндпоинты, форматы, коды ошибок.
> Внутренняя реализация не описывается — тестировщик проверяет поведение через HTTP.

---

## 1. Общие сведения

- Базовый префикс: `/api/devices`
- Формат: JSON, кодировка UTF-8
- Даты — ISO 8601 (RFC 3339), микросекунды, смещение `+00:00`
- `id` — целое положительное (PostgreSQL INTEGER, 1..2 147 483 647)

## 2. Эндпоинты

| Метод | Путь | Назначение | Успех |
|---|---|---|---|
| GET | `/api/devices` | список (`?limit=&offset=`) | 200 |
| POST | `/api/devices` | создание | 201 |
| GET | `/api/devices/<id>` | один прибор | 200 |
| PUT | `/api/devices/<id>` | обновление (частичное) | 200 |
| DELETE | `/api/devices/<id>` | удаление | 204 |

## 3. Наследование значений (ключевая особенность)

Прибор ссылается на проектный стандарт (`project_standard`). Девять полей **наследуются**:

`ip_rating_id`, `ex_marking_id`, `climate_rating_id`, `wetted_material_id`, `body_material_id`, `process_connection_type_id`, `process_connection_size`, `cable_entry_type_id`, `cable_entry_count`.

**Правило:**
- В `device` поле `NULL` → эффективное значение берётся из стандарта.
- В `device` поле заполнено → это переопределение (override).
- Если и в стандарте `NULL` → эффективное `NULL`.

**Ответ GET/POST/PUT — эффективные значения в основных полях + список `overrides`:**

```json
{
  "id": 1,
  "tag": "PT-101",
  "project_standard_id": 5,
  "ip_rating_id": 7,
  "overrides": ["ip_rating_id"],
  ...
}
```

- `ip_rating_id = 7` — эффективное значение (override или из стандарта).
- `overrides` — список наследуемых полей, переопределённых в приборе. Поле из стандарта (без override) в список не входит. Пустой список — все из стандарта.
- Непереопределённое поле с `NULL` и в стандарте — `null` в ответе, в `overrides` нет.

**Поля уровня 3 не наследуются** (в `overrides` никогда не попадают): `range_min`, `range_max`, `range_unit_id`, `process_medium`, `design_pressure`, `design_temperature`, `operating_pressure`, `operating_temperature`, `process_range`, `purchase_status_id`, `purchase_basis`, `room_id`, `mounting_type_id`, `mounting_drawing_ref`.

## 4. Создание (POST)

**Тело:** JSON-объект. Обязательные: `tag`, `project_standard_id`. Остальные — необязательные.

- Наследуемое поле: **не передано** или `null` → наследовать (override не создаётся).
- Наследуемое поле: **значение** → override.
- Поле уровня 3: **не передано** или `null` → пусто.
- Поля аудита в теле → 400 «Неизвестные поля».

**Ответ 201:** эффективные значения + `overrides`.

## 5. Обновление (PUT)

Частичное: переданы только изменяемые поля. Пустой `{}` → 400.

- Наследуемое поле: **не передано** → не трогать (override как был).
- Наследуемое поле: **значение** → установить override.
- Наследуемое поле: **`null`** → **сбросить override** (эффективное = из стандарта).
- Поле уровня 3: **`null`** → пусто.
- Обязательные (`tag`, `project_standard_id`): `null` → 400.

**Смена `project_standard_id`:** разрешена. Переопределения сохраняются, эффективные значения пересчитываются от нового стандарта.

**Ответ 200:** эффективные значения + `overrides`. `updated_at` меняется, в том числе при PUT с идентичными значениями (no-op).

## 6. Формат ошибок

`{"error": "текст", "details": {...}}` — `details` необязателен.

| Код | Условие | `details` |
|---|---|---|
| 400 | Неизвестное поле | `fields`: полный отсортированный список |
| 400 | Отсутствует обязательное поле (POST) | `field` |
| 400 | `null` в обязательном | `field` |
| 400 | Строка: не строка / пустая / длиннее max_length | `field` |
| 400 | Целое: не int или bool | `field` |
| 400 | Число (numeric): не int/float/Decimal или bool | `field` |
| 400 | FK: не int/bool или запись не найдена | `field`, `ref`, `id` |
| 400 | CHECK `range_max >= range_min` | `constraint` |
| 400 | PUT без полей | — |
| 400 | `limit`/`offset` не целые или вне диапазона | `field` |
| 404 | Прибор не найден (включая `id` вне диапазона INTEGER) | — |
| 409 | Дубликат `tag` | `unique: ["tag"]`, `values` |

**Порядок проверок POST:** неизвестное поле → отсутствует обязательное → тип/длина/пустота → FK → UNIQUE.

**Порядок проверок PUT:** прибор существует (404) → неизвестное поле → тип/длина → FK → пустой набор → UNIQUE.

## 7. Поля прибора

| Поле | Тип | Обязательное | max_length | Наследуемое |
|---|---|---|---|---|
| `tag` | str | да | 100 | нет |
| `project_standard_id` | FK project_standard | да | — | нет |
| `ip_rating_id` | FK ip-rating | нет | — | да |
| `ex_marking_id` | FK ex-marking | нет | — | да |
| `climate_rating_id` | FK climate-rating | нет | — | да |
| `wetted_material_id` | FK wetted-material | нет | — | да |
| `body_material_id` | FK body-material | нет | — | да |
| `process_connection_type_id` | FK process-connection-type | нет | — | да |
| `process_connection_size` | str | нет | 100 | да |
| `cable_entry_type_id` | FK cable-entry-type | нет | — | да |
| `cable_entry_count` | int | нет | — | да |
| `range_min` | numeric | нет | — | нет |
| `range_max` | numeric | нет | — | нет |
| `range_unit_id` | FK unit | нет | — | нет |
| `process_medium` | str | нет | 200 | нет |
| `design_pressure` | numeric | нет | — | нет |
| `design_temperature` | numeric | нет | — | нет |
| `operating_pressure` | numeric | нет | — | нет |
| `operating_temperature` | numeric | нет | — | нет |
| `process_range` | str | нет | 200 | нет |
| `purchase_status_id` | FK purchase-status | нет | — | нет |
| `purchase_basis` | str | нет | 500 | нет |
| `room_id` | FK room | нет | — | нет |
| `mounting_type_id` | FK mounting-type | нет | — | нет |
| `mounting_drawing_ref` | str | нет | 500 | нет |
| `created_by`, `created_at`, `updated_by`, `updated_at` | аудит | — | — | — |

## 8. Что покрыть тестами

1. **Happy path:** создание (минимальное и с полями уровня 3), чтение, обновление, удаление.
2. **Наследование:** все из стандарта (`overrides` пуст); одно переопределение; пустой стандарт → NULL; сброс через `null`; смена стандарта (переопределения сохраняются, остальное пересчитывается); поле уровня 3 `null` → пусто, в `overrides` не попадает.
3. **Границы:** `range_min == range_max`; только `range_max`; только `range_min`.
4. **Негативные:** все коды из раздела 6.
5. **Инварианты:** `overrides` содержит только переопределённые; `created_*` не меняются при PUT; `updated_at` меняется при no-op PUT; поля аудита в теле → 400.

## 9. Пробелы в спецификации

1. **Формат `Decimal` в JSON.** Numeric-поля (`range_min`, `design_pressure` и др.) отдаются как JSON-число (`1.6`), не строка. Точность — float. Тест на точность не писать.
2. **Порядок `overrides`.** Список в фиксированном порядке определения полей (не алфавитном). Проверять через `set`, не строгим списком.
3. **`overrides` для поля, override которого равен значению стандарта.** Если в приборе явно задано значение, совпадающее со стандартом, — это всё равно override (входит в `overrides`). Контракт это фиксирует: override = «поле заполнено в device», не «отличается от стандарта».
4. **Смена `project_standard_id` на несуществующий** → 400 (`details.field`, `ref`, `id`), FK-проверка.
5. **Сигналы при смене стандарта** не пересоздаются (CRUD сигналов ещё нет). Не тестируется.
6. **История переопределений** (`device_override_history`) — отдельная задача, не реализована. `device_override_history` не заполняется; «отслеживаемо» — только через `updated_by`/`updated_at`.