# REG-ARCH: Структура базы данных Register

**Проект:** KIP_Register
**Класс:** B (живой) — правится после утверждения новых ADR, от которых зависит
**Источник:** дистилляция решений из `REG-ADR-001`, `REG-ADR-002`
**Контракт:** KIP_Core v1.1
**Связанные документы:** `CORE-ARCH-data-model.md`, `REG-SPEC.md`, `REG-ADR-002-db-implementation.md`

> Документ содержит только решения — структуру таблиц, полей, связей, ограничений.
> Обоснования — в ADR. При сомнениях — обращение к ADR.

---

## 1. Рамка

Структура реализует модель `CORE-ARCH-data-model.md` (Core v1.1) средствами PostgreSQL по решениям `REG-ADR-002`:

- наследование трёх уровней — joined-table на явных внешних ключах, без `INHERITS`;
- адреса сегмента — exclusive FK + CHECK;
- M:N «сигналы ↔ сегменты» — чистая ассоциативная таблица;
- занятость жил — SQL-агрегат, не хранится;
- аудит — поля в строке + отдельные таблицы истории переопределяемых полей.

Сущности сверх модели Core не вводятся. Клеммные коробки и шкафы/панели присутствуют как адреса сегмента в минимальном составе (идентификатор и обозначение) — модель называет их адресами, детализация не задана.

## 2. Состав таблиц

| Группа | Таблицы |
|---|---|
| Справочники | `ref_device_type`, `ref_manufacturer`, `ref_device_model`, `ref_electrical_implementation`, `ref_setpoint_level`, `ref_ip_rating`, `ref_ex_marking`, `ref_climate_rating`, `ref_wetted_material`, `ref_body_material`, `ref_process_connection_type`, `ref_cable_entry_type`, `ref_unit`, `ref_document`, `ref_purchase_status`, `ref_control_system`, `ref_room`, `ref_mounting_type` |
| Проектный стандарт (уровень 2) | `project_standard`, `project_standard_signal` |
| Прибор (уровень 3) | `device`, `device_document` |
| Сигнал (уровень 3) | `signal` |
| Адреса | `junction_box`, `cabinet` |
| Физический сегмент | `segment`, `segment_signal` |
| Аудит переопределений | `device_override_history`, `signal_override_history` |

## 3. Справочники

Все справочники — таблицы с суррогатным `id` и содержательными полями. Состав полей — по модели Core.

**Поля аудита (CORE-ADR-013).** В каждой из 18 таблиц справочников — четыре поля аудита последнего изменения: `created_by` (text, NOT NULL, default `'system'`), `created_at` (timestamptz, NOT NULL, default `now()`), `updated_by` (text, NOT NULL, default `'system'`), `updated_at` (timestamptz, NOT NULL, default `now()`). Полная история изменений для справочников не ведётся. Поля аудита реализованы миксином `AuditMixin`; в таблице ниже они не повторяются.

| Таблица | Поля (кроме `id` и аудита) | Ограничения |
|---|---|---|
| `ref_device_type` | `name` | `name` уникально |
| `ref_manufacturer` | `name` | `name` уникально |
| `ref_device_model` | `name`, `device_type_id` → `ref_device_type`, `manufacturer_id` → `ref_manufacturer` | `(name, manufacturer_id)` уникально |
| `ref_electrical_implementation` | `name`, `core_count` | `core_count` > 0; ровно одно число жил на запись |
| `ref_setpoint_level` | `code` | `code` уникален; стартовые значения `HHH`, `HH`, `H`, `L`, `LL`, `LLL` |
| `ref_ip_rating` | `code` | `code` уникален |
| `ref_ex_marking` | `code` | `code` уникален |
| `ref_climate_rating` | `code` | `code` уникален |
| `ref_wetted_material` | `name` | `name` уникально |
| `ref_body_material` | `name` | `name` уникально |
| `ref_process_connection_type` | `name` | `name` уникально |
| `ref_cable_entry_type` | `name` | `name` уникально |
| `ref_unit` | `name` | `name` уникально |
| `ref_document` | `doc_type`, `number`, `revision`, `name` | `(doc_type, number, revision)` уникально |
| `ref_purchase_status` | `name` | `name` уникально |
| `ref_control_system` | `name` | `name` уникально; стартовые значения РСУ, ПАЗ, ПЛК |
| `ref_room` | `number`, `name`, `deck`, `construction_area` | `number` уникален |
| `ref_mounting_type` | `name` | `name` уникально; стартовые значения — данные проекта |

## 4. Проектный стандарт (уровень 2)

### 4.1. `project_standard`

Стандарт для модели на проекте. Задаёт значения по умолчанию для характеристик прибора.

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `device_model_id` | FK → `ref_device_model` | NOT NULL |
| `name` | text | NOT NULL |
| `ip_rating_id` | FK → `ref_ip_rating` | nullable |
| `ex_marking_id` | FK → `ref_ex_marking` | nullable |
| `climate_rating_id` | FK → `ref_climate_rating` | nullable |
| `wetted_material_id` | FK → `ref_wetted_material` | nullable |
| `body_material_id` | FK → `ref_body_material` | nullable |
| `process_connection_type_id` | FK → `ref_process_connection_type` | nullable |
| `process_connection_size` | text | nullable |
| `cable_entry_type_id` | FK → `ref_cable_entry_type` | nullable |
| `cable_entry_count` | integer | nullable, > 0 |

Ограничение: `(device_model_id, name)` уникально.

Параметры процесса и диапазон измерений в стандарт не входят — по модели они уровня 3 и не наследуются.

### 4.2. `project_standard_signal`

Состав сигналов стандарта (жёстко задаётся на уровне 2) и значения по умолчанию для сигналов.

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `project_standard_id` | FK → `project_standard` | nullable; NULL — черновик без стандарта (CORE-ADR-014) |
| `position` | text | NOT NULL; `AI1`, `AO1`, `DI1`, `DO1`… |
| `electrical_implementation_id` | FK → `ref_electrical_implementation` | nullable (значение по умолчанию) |
| `setpoint_level_id` | FK → `ref_setpoint_level` | nullable |
| `setpoint_value` | numeric | nullable; у части сигналов уставки отсутствуют |

Ограничение: `(project_standard_id, position)` уникально.

## 5. Прибор (уровень 3)

### 5.1. `device`

Прибор ссылается на проектный стандарт; стандарт — на модель. `project_standard_id` nullable: прибор может быть создан как черновик (только `tag`), стандарт назначается позже. При назначении/смене стандарта сигналы прибора пересоздаются по шаблону `project_standard_signal` нового стандарта; `control_system_id` = NULL, переопределения сигналов сбрасываются. При сбросе в NULL сигналы удаляются (CORE-ADR-014).

Поля характеристик и параметров процесса — nullable. `NULL` означает «наследовать из стандарта» (для полей, которые наследуются). `NOT NULL` — переопределение на уровне 3.

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `tag` | text | NOT NULL, уникален в проекте |
| project_standard_id | FK → project_standard | nullable; NULL — прибор создан как черновик, стандарт будет назначен позже|
| `ip_rating_id` | FK → `ref_ip_rating` | nullable; NULL — из стандарта |
| `ex_marking_id` | FK → `ref_ex_marking` | nullable; NULL — из стандарта |
| `climate_rating_id` | FK → `ref_climate_rating` | nullable; NULL — из стандарта |
| `wetted_material_id` | FK → `ref_wetted_material` | nullable; NULL — из стандарта |
| `body_material_id` | FK → `ref_body_material` | nullable; NULL — из стандарта |
| `process_connection_type_id` | FK → `ref_process_connection_type` | nullable; NULL — из стандарта |
| `process_connection_size` | text | nullable; NULL — из стандарта |
| `cable_entry_type_id` | FK → `ref_cable_entry_type` | nullable; NULL — из стандарта |
| `cable_entry_count` | integer | nullable; NULL — из стандарта |
| `range_min` | numeric | nullable; диапазон измерений, вводится вручную, не наследуется |
| `range_max` | numeric | nullable |
| `range_unit_id` | FK → `ref_unit` | nullable |
| `process_medium` | text | nullable; параметр процесса, уровень 3 |
| `design_pressure` | numeric | nullable |
| `design_temperature` | numeric | nullable |
| `operating_pressure` | numeric | nullable |
| `operating_temperature` | numeric | nullable |
| `process_range` | text | nullable |
| `purchase_status_id` | FK → `ref_purchase_status` | nullable |
| `purchase_basis` | text | nullable |
| `room_id` | FK → `ref_room` | nullable |
| `mounting_type_id` | FK → `ref_mounting_type` | nullable |
| `mounting_drawing_ref` | text | nullable |
| `created_by` | text | NOT NULL |
| `created_at` | timestamptz | NOT NULL |
| `updated_by` | text | NOT NULL |
| `updated_at` | timestamptz | NOT NULL |

Ограничение: `range_max` ≥ `range_min`, если оба заданы.

### 5.2. `device_document`

Связь «прибор ↔ документ» — M:N, без ограничения количества.

| Поле | Тип / связь |
|---|---|
| `device_id` | FK → `device`, ON DELETE CASCADE |
| `document_id` | FK → `ref_document`, ON DELETE CASCADE |

PK составной `(device_id, document_id)`.

## 6. Сигнал (уровень 3)

### 6.1. `signal`

Сигнал — часть прибора. Позиция задаётся составом стандарта; на уровне 3 не меняется. Переопределяемые поля — `NULL` означает «из стандарта».

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `device_id` | FK → `device`, ON DELETE CASCADE | NOT NULL |
| `position` | text | NOT NULL |
| `electrical_implementation_id` | FK → `ref_electrical_implementation` | nullable; NULL — из стандарта |
| `setpoint_level_id` | FK → `ref_setpoint_level` | nullable; NULL — из стандарта |
| `setpoint_value` | numeric | nullable; NULL — из стандарта |
| `control_system_id` | FK → `ref_control_system` | nullable; не наследуется, NULL при автосоздании, заполняется вручную (CORE-ADR-014) |
| `created_by` | text | NOT NULL |
| `created_at` | timestamptz | NOT NULL |
| `updated_by` | text | NOT NULL |
| `updated_at` | timestamptz | NOT NULL |

Ограничение: `(device_id, position)` уникально.

## 7. Адреса сегмента

### 7.1. `junction_box`

| Поле | Тип | Правило |
|---|---|---|
| `id` | PK | — |
| `designation` | text | NOT NULL, уникален в проекте |

### 7.2. `cabinet`

| Поле | Тип | Правило |
|---|---|---|
| `id` | PK | — |
| `designation` | text | NOT NULL, уникален в проекте |

## 8. Физический сегмент

### 8.1. `segment`

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `index` | text | NOT NULL, уникален в проекте |
| `address_a_device_id` | FK → `device` | nullable |
| `address_a_junction_box_id` | FK → `junction_box` | nullable |
| `address_a_cabinet_id` | FK → `cabinet` | nullable |
| `address_b_device_id` | FK → `device` | nullable |
| `address_b_junction_box_id` | FK → `junction_box` | nullable |
| `address_b_cabinet_id` | FK → `cabinet` | nullable |
| `cable_mark` | text | nullable |
| `core_count` | integer | nullable, > 0; из каталога |
| `length` | numeric | nullable, ≥ 0 |
| `shield` | boolean | nullable |
| `armor` | boolean | nullable |
| `spare_cores` | integer | nullable, ≥ 0; обратные жилы, по умолчанию 1 для дискретных, редактируемо |
| `created_by` | text | NOT NULL |
| `created_at` | timestamptz | NOT NULL |
| `updated_by` | text | NOT NULL |
| `updated_at` | timestamptz | NOT NULL |

Ограничения:

- ровно один адрес A заполнен: `CHECK (num_nonnulls(address_a_device_id, address_a_junction_box_id, address_a_cabinet_id) = 1)`;
- ровно один адрес B заполнен: `CHECK (num_nonnulls(address_b_device_id, address_b_junction_box_id, address_b_cabinet_id) = 1)`;
- адрес A и адрес B не совпадают (не тот же прибор / та же коробка / тот же шкаф).
- FK адресов (`address_a_*`, `address_b_*` → `device`/`junction_box`/`cabinet`) — NO ACTION: сегмент самостоятельный физический объект, удаление прибора-адреса блокируется (409), пока сегмент не переназначен.

### 8.2. `segment_signal`

| Поле | Тип / связь |
|---|---|
| `signal_id` | FK → `signal`, ON DELETE CASCADE |
| `segment_id` | FK → `segment`, ON DELETE CASCADE |

PK составной `(signal_id, segment_id)`. Дополнительный индекс `(segment_id, signal_id)`.

Занятость жил не хранится: вычисляется агрегатом `SUM(ref_electrical_implementation.core_count)` по связанным сигналам.

## 9. Аудит переопределений

Поля `created_by` / `updated_by` / даты — в `device` и `signal`. История — отдельные таблицы только для переопределяемых полей уровня 3.

### 9.1. `device_override_history`

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `device_id` | FK → `device`, ON DELETE CASCADE | NOT NULL |
| `field_name` | text | NOT NULL; имя переопределяемого поля |
| `old_value` | text | nullable |
| `new_value` | text | nullable |
| `changed_by` | text | NOT NULL |
| `changed_at` | timestamptz | NOT NULL |

### 9.2. `signal_override_history`

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `signal_id` | FK → `signal`, ON DELETE CASCADE | NOT NULL |
| `field_name` | text | NOT NULL |
| `old_value` | text | nullable |
| `new_value` | text | nullable |
| `changed_by` | text | NOT NULL |
| `changed_at` | timestamptz | NOT NULL |

## 10. Индексы

- Все внешние ключи — индексируются.
- `device.tag` — уникальный индекс.
- `segment.index` — уникальный индекс.
- `ref_room.number` — уникальный индекс.
- `segment_signal` — PK `(signal_id, segment_id)` + индекс `(segment_id, signal_id)`.

## 11. Открытые вопросы

1. **Переопределение на пустое значение.** `NULL` означает «наследовать». Явно переопределить значение на «пусто» в модели не требуется; если потребуется — новое решение, не структура.
2. **Число жил сегмента** — `core_count` хранится в `segment` как физический атрибут (из каталога). Источник каталога марок кабелей моделью не задан; уточняется при реализации.
3. **Номера жил** в связи «сигнал ↔ сегмент» — моделью Core не предусмотрены; при необходимости — запрос в Core.
4. **Детализация `junction_box` и `cabinet`** — минимальна (обозначение). Если понадобятся атрибуты (помещение, тип) — это расширение модели, запрос в Core.