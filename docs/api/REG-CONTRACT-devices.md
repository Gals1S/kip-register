# REG-CONTRACT: API приборов Register

**Проект:** KIP_Register
**Версия контракта Core:** KIP_Core v1.1
**Дата:** 15.11.2026
**Задание:** `CORE-TASK-004-devices-crud.md`, `CORE-TASK-005-api-error-format.md`
**Назначение:** карта контрактов для независимого Black-box тестирования API приборов.

> Документ описывает внешнее поведение API: эндпоинты, форматы, коды ошибок.
> Внутренняя реализация не описывается — тестировщик проверяет поведение через HTTP.

---

## 1. Общие сведения

- Базовый префикс: `/api/devices`
- Формат: JSON, кодировка UTF-8
- Даты — ISO 8601 (RFC 3339), микросекунды, смещение `+00:00` (UTC)
- `id` — целое положительное (PostgreSQL INTEGER, 1..2 147 483 647)

## 2. Эндпоинты

| Метод | Путь | Назначение | Успех |
|---|---|---|---|
| GET | `/api/devices` | список (`?limit=&offset=`) | 200 |
| POST | `/api/devices` | создание | 201 |
| GET | `/api/devices/<id>` | один прибор | 200 |
| PUT | `/api/devices/<id>` | обновление (частичное) | 200 |
| DELETE | `/api/devices/<id>` | удаление | 204 |

### 2.1. GET /api/devices — список приборов

**Query-параметры (необязательные):**
- `limit` — целое, 0..10000. Ограничивает число записей.
- `offset` — целое, ≥ 0. Пропускает первые N записей.

Дефолты: нет `limit` — все записи (без ограничения); нет `offset` — 0.

**Ответ 200:**
```json
{
  "items": [
    {
      "id": 1,
      "tag": "PT-101",
      "project_standard_id": 5,
      "ip_rating_id": 7,
      "overrides": ["ip_rating_id"],
      "created_by": "system",
      "created_at": "2026-11-15T18:00:00.123456+00:00",
      "updated_by": "system",
      "updated_at": "2026-11-15T18:00:00.123456+00:00",
      ...
    }
  ],
  "total": 1
}
```

- Каждый элемент `items` — **полный объект прибора**, как в `GET /api/devices/<id>`: все поля раздела 7 + `overrides` + аудит; эффективные значения наследуемых полей вычислены.
- `total` — общее число приборов, `COUNT(*)` по всей таблице. **Не зависит** от `limit`/`offset` (при `limit=0` — полное число).
- Порядок `items` — по возрастанию `id` (реализация). Контракт порядок не гарантирует — см. раздел 9.2.
- Пустая таблица: `items == []`, `total == 0`, код 200.
- Неизвестные query-параметры (`?tag=...`) игнорируются — см. раздел 9.2.

**Ошибки:**
- `limit` не целое, < 0 или > 10000 → 400
- `offset` не целое или < 0 → 400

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

**Системные имена ограничений БД (`ck_...`, `fk_...`, `uq_...`, `pk_...`) в ответах API не используются** (CORE-TASK-005, П.2). Вместо них — стабильные коды `code` и человекочитаемый `message`.

| Код | Условие | `details` |
|---|---|---|
| 400 | Тело запроса не JSON-объект | — |
| 400 | Неизвестное поле | `fields`: полный отсортированный список |
| 400 | Отсутствует обязательное поле (POST) | `field` |
| 400 | `null` в обязательном | `field` |
| 400 | Строка: не строка / пустая / длиннее max_length | `field` |
| 400 | Целое: не int или bool | `field` |
| 400 | Число (numeric): не int/float/Decimal или bool | `field` |
| 400 | Поле FK: не int или bool | `field` |
| 400 | Поле FK: запись не найдена | `field`, `ref` (kebab-case), `id` |
| 400 | CHECK `range_max >= range_min` | `code`: `range_error`, `message` |
| 400 | PUT без полей | — |
| 400 | `limit`/`offset` не целые или вне диапазона | `field` |
| 404 | Прибор не найден (включая `id` вне диапазона INTEGER) | — |
| 404 | Нецелый id в пути (`abc`, `1.5`, `-1`, `1e3`, `%205`) — не матчится роутером; тело JSON, текст `error` стандартный | — |
| 409 | Дубликат `tag` — штатная проверка | `unique: ["tag"]`, `values: {"tag": ...}` |
| 409 | Дубликат `tag` — race-ветка (гонка) | `unique: ["tag"]`, `values: {"tag": ...}` |

**Уникальность `tag` — глобальная**, по всей таблице `device`. Не ограничена `project_standard_id`: два прибора с одинаковым `tag` при разных стандартах → 409.

**`tag` освобождается после DELETE.** Физическое удаление, не soft-delete: создать `PT-1` → DELETE → снова создать `PT-1` → 201.

**CHECK `range_max >= range_min` применяется к итоговой строке БД** после INSERT/UPDATE, не к отдельным переданным полям. Если любое из полей `NULL` — CHECK проходит (SQL UNKNOWN). Поэтому POST с одним полем (или с `null`) → 201; PUT, после которого итоговая строка противоречива (например, `range_min=5` при `range_max=4`), → 400, `code: range_error`.

**Значения `code`:**

| `code` | Когда | Пример |
|---|---|---|
| `range_error` | CHECK `range_max >= range_min` | `range_min=5, range_max=4` |
| `value_error` | прочие CHECK | — |
| `in_use` | FK при удалении | прибор используется |
| `reference_error` | FK при вставке/обновлении (race) | ссылка на несуществующее |
| `duplicate_id` | PK (race) | id уже существует |
| `integrity_error` | неизвестное ограничение | — |

**`ref` в ошибках FK** — kebab-case, как у справочников: `"project-standard"` для `project_standard_id`, `"ip-rating"` для `ip_rating_id` и т.д. (CORE-TASK-005, П.3).

**Порядок проверок POST:** неизвестное поле → отсутствует обязательное → тип/длина/пустота → FK → UNIQUE.

**Порядок проверок PUT (строгий):** прибор существует (404) → неизвестное поле → тип/длина → FK → пустой набор → UNIQUE. «PUT без полей» (400, без `details`) — только для буквально пустого `{}`: если переданы только неизвестные поля (включая поля аудита), срабатывает более ранняя проверка «неизвестное поле» → 400, `details.fields`.

## 7. Поля прибора

| Поле | Тип | Обязательное | max_length | Наследуемое |
|---|---|---|---|---|
| `tag` | str | да | 100 | нет |
| `project_standard_id` | FK project-standard | да | — | нет |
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

## 8. Правила валидации

- **Строки:** тип `str`, после `strip()` не пустая, длина ≤ `max_length`. **Все строковые значения очищаются от пробелов по краям до валидации и записи** (CORE-TASK-005, П.1): `"  X  "` → `"X"`; `"   "` → 400. Для наследуемого `process_connection_size` override пустой строкой невозможен; сброс — только через `null`.
- **Целые:** `int`, не `bool`.
- **Numeric:** `int`, `float` или `Decimal`, не `bool`. Отдаётся как JSON-число.
- **FK:** `int`, не `bool`, запись существует.
- **NULL:** nullable — допустим; обязательное — 400, `details.field`.
- **Аудит:** `created_by`/`updated_by` — строка, не `null` (текущее значение `"system"` — заглушка до аутентификации, характеризационно; строгий тест на точное значение не писать); `created_at` = `updated_at` при создании; ISO 8601 UTC.

## 9. Пробелы в спецификации (закрытые и открытые)

### 9.1. Закрытые

1. **Формат `created_at`/`updated_at`.** ISO 8601, UTC (`+00:00`), микросекунды (6 цифр не гарантированы при `μs == 0`). Строгий тест — `+00:00`, `T`, `fromisoformat`.
2. **Strip-нормализация.** Все строки очищаются до валидации и записи (CORE-TASK-005, П.1).
3. **Системные имена ограничений в API.** `code` + `message` вместо `constraint` (CORE-TASK-005, П.2).
4. **`ref` для `project_standard_id`.** `"project-standard"` (kebab-case), как у справочников (CORE-TASK-005, П.3).
5. **Race-ветка 409.** Формат `unique` + `values`, как штатная проверка (CORE-TASK-005, П.4).
6. **Состав `items` списка.** Полный объект прибора + `overrides` + аудит; `total` — `COUNT(*)`, не зависит от `limit`/`offset`.
7. **Область уникальности `tag`.** Глобальная, не в пределах `project_standard_id`.
8. **`tag` после DELETE.** Освобождается (физическое удаление).

### 9.2. Открытые (приняты как есть)

1. **Формат `Decimal` в JSON.** Numeric-поля — JSON-число (`1.6`), точность float. Тест на точность не писать.
2. **Порядок `overrides`.** Фиксированный порядок определения полей (не алфавитный). Проверять через `set`.
3. **`overrides` для override, равного значению стандарта.** Всё равно override (входит в `overrides`). Override = «поле заполнено в device», не «отличается от стандарта».
4. **Смена `project_standard_id` на несуществующий** → 400 (`field`, `ref`, `id`).
5. **Сигналы при смене стандарта** не пересоздаются (CRUD сигналов ещё нет).
6. **История переопределений** (`device_override_history`) — отдельная задача; «отслеживаемо» — `updated_by`/`updated_at`.
7. **`device_document` RESTRICT при DELETE** — отложено до CRUD документов.
8. **Микросекунды ISO 8601** — 6 цифр не гарантированы.
9. **`updated_at > old` при PUT** — только `!=`, монотонность не гарантирована.
10. **`created_at == updated_at` при POST** — характеризационный.
11. **`created_by`/`updated_by == "system"`** — заглушка; строгий только «строка, не null».
12. **`NaN`/`Infinity` в numeric** — не зафиксировано, не тестируется.
13. **`cable_entry_count < 0`** — диапазон не задан, CHECK нет.
14. **Порядок CHECK относительно тип-валидации** — тип раньше; характеризационный.
15. **Регистр полей (`Tag`)** — не нормализуется, unknown; характеризационный.
16. **DELETE с query/телом** — игнорируется; характеризационный.
17. **Неизвестные query-параметры** — игнорируются; характеризационный.
18. **Порядок `items` в списке.** Реализация сортирует по `id`, контракт не гарантирует. Проверять membership по `id` (через `set`) или характеризационно — строгий тест на порядок не писать.
19. **Парсинг `limit`/`offset`** — как в `REG-CONTRACT-refs.md`, раздел 8.2 п.1: `int()`-совместимые формы, характеризационные.
20. **Дефолт при отсутствии `limit`/`offset`** — все записи, `offset=0`; характеризационный.