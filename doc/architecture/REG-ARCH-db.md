# REG-ARCH: Структура базы данных Register

**Проект:** KIP_Register
**Класс:** B (живой) — правится по мере развития решений
**Контракт:** KIP_Core
**Связанные документы:** `CORE-ARCH-data-model.md`, `REG-SPEC.md`, `REG-ADR-003-docs-sync-with-core.md`

> Настоящий документ — источник правды по реализации БД Register. Бизнес-модель — источник правды по содержанию: `CORE-ARCH-data-model.md`. ADR — исторические артефакты решений.

---

## Синхронизация со смежными документами

- REG-ADR-014: в тексте ADR-014 поле `device.project_standard_id` обозначает то же поле, что `device.ref_device_model_id` в настоящем документе; историческое имя в ADR-014 сохранено, каноническое имя — по настоящему документу.

---

## 1. Рамка

Структура реализует модель `CORE-ARCH-data-model.md` средствами PostgreSQL (ревизия — `REG-ADR-003`):

- **Многопроектность:** одна БД содержит несколько проектов. Все проектные сущности имеют `project_id` и уникальны в рамках проекта. Сущности Проекта (помещения, документы, узлы) не имеют аналогов в Библиотеке.
- **Два уровня данных:** Библиотека (глобальные справочники и шаблоны, одна на систему) и Проект (экземпляры). Наследования составов нет: состав сигналов прибора создаётся по библиотечному шаблону модели; заводские характеристики — из модели каталога.
- **Переопределения:** единый паттерн для характеристик прибора, шкафа, коробки и полей сигнала — NULL означает «наследуется из модели/типа»; NOT NULL — индивидуальное переопределение. Фактическое значение = переопределение, если задано, иначе значение модели/типа, если в нём задано, иначе не заполнено. У сущности без назначенной модели/типа NULL — не заполнено.
- Адреса Связи — exclusive FK + CHECK.
- M:N «сигналы ↔ Связи» — таблица `segment_signal`, хранится как **кэш результатов трассировки** (ручной привязки сигнала к кабелю нет — раздел 5 модели Core, примечание 2).
- Занятость жил не хранится: SQL-агрегат по `segment_signal` для вывода кабельного журнала; диагностика переполнения (4) — по участкам (парам узлов) с учётом всех параллельных Связей.
- Аудит — поля в строке + отдельные таблицы истории переопределяемых полей.
- Принадлежность узла помещению и всех связанных сущностей своему проекту — контроль на уровне
  приложения (единое правило для `device`, `cabinet`, `junction_box`, `segment`); в построчных
  правилах не повторяется.


Терминология: узлы — Прибор, Шкаф, Коробка; кабель — Связь. Понятия «уровень 2 / уровень 3», «физический сегмент» и «Модель на проекте» (ADR-002) упразднены; чтение старых ADR — с учётом трактовки `REG-ADR-003`.

Сущности сверх модели Core не вводятся: перечень сущностей и полей следует модели Core; допустимы лишь элементы реализации, не расширяющие предметную область (технические таблицы аудита, контрольные поля для выражения ограничений — например, `doc_type_id` в `device_document`).

## 2. Состав таблиц

| Группа | Таблицы |
|---|---|
| Проект | `project` |
| Справочники (Библиотека) | `ref_device_type`, `ref_manufacturer`, `ref_device_model`, `ref_device_model_signal`, `ref_electrical_implementation`, `ref_setpoint_level`, `ref_ip_rating`, `ref_ex_marking`, `ref_climate_rating`, `ref_wetted_material`, `ref_body_material`, `ref_process_connection_type`, `ref_cable_entry_type`, `ref_unit`, `ref_purchase_status`, `ref_control_system`, `ref_mounting_type`, `ref_document_type`, `ref_cable_mark`, `ref_cabinet_type`, `ref_junction_box_type` |
| Проектные сущности | `room`, `document`, `junction_box`, `cabinet` |
| Прибор | `device`, `device_document` |
| Сигнал | `signal` |
| Связи | `segment`, `segment_signal` |
| Аудит переопределений | `device_override_history`, `signal_override_history` |

`ref_room` и `ref_document` упразднены: помещения и документы — сущности Проекта (разделы 6.1, 6.2).

## 3. Проект

### 3.1. `project`

| Поле | Тип | Правило |
|---|---|---|
| `id` | PK | — |
| `code` | text | NOT NULL, уникален глобально — идентификатор проекта в системе |
| `name` | text | NOT NULL — человекочитаемое название |
| `tag_prefix` | text | nullable; справочная информация для формирования документов; ограничений в БД не несёт |

Удаление `project` каскадно удаляет все проектные данные проекта.

## 4. Справочники

Все справочники — глобальные (Библиотека), таблицы с суррогатным `id` и содержательными полями. Состав полей — по модели Core.

**Поля аудита (CORE-ADR-013).** В каждой таблице справочников — четыре поля аудита последнего изменения: `created_by` (text, NOT NULL, default `'system'`), `created_at` (timestamptz, NOT NULL, default `now()`), `updated_by` (text, NOT NULL, default `'system'`), `updated_at` (timestamptz, NOT NULL, default `now()`). Полная история изменений для справочников не ведётся. Поля аудита реализованы миксином `AuditMixin`; в таблице ниже не повторяются.

| Таблица | Поля (кроме `id` и аудита) | Ограничения |
|---|---|---|
| `ref_device_type` | `name` | `name` уникально |
| `ref_manufacturer` | `name` | `name` уникально |
| `ref_device_model` | `name`, `device_type_id` → `ref_device_type`, `manufacturer_id` → `ref_manufacturer`, заводские характеристики (см. 4.1) | `(name, manufacturer_id)` уникально |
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
| `ref_purchase_status` | `name` | `name` уникально |
| `ref_control_system` | `name` | `name` уникально; стартовые значения РСУ, ПАЗ, ПЛК |
| `ref_mounting_type` | `name` | `name` уникально; стартовое наполнение — процесс инициализации БД |
| `ref_document_type` | `name` | `name` уникально; «Схема соединений», «Опросный лист» и т. п. |
| `ref_cable_mark` | `name`, `core_count`, `core_section`, `shield`, `armor` | `name` уникально; `core_count` > 0; `core_section` > 0 |
| `ref_cabinet_type` | `name`, заводские значения по умолчанию: `default_control_system_id` → `ref_control_system`, `default_ip_rating_id` → `ref_ip_rating`, `default_ex_marking_id` → `ref_ex_marking` (см. 4.2) | `name` уникально |
| `ref_junction_box_type` | `name`, заводские значения по умолчанию: `default_ip_rating_id` → `ref_ip_rating`, `default_ex_marking_id` → `ref_ex_marking` (см. 4.2) | `name` уникально |

### 4.1. Заводские характеристики в `ref_device_model`

Модель каталога хранит стандартные (заводские) значения характеристик прибора. Все поля nullable — NULL означает «не указано в каталоге»:

| Поле | Тип / связь | Правило |
|---|---|---|
| `ip_rating_id` | FK → `ref_ip_rating` | nullable |
| `ex_marking_id` | FK → `ref_ex_marking` | nullable |
| `climate_rating_id` | FK → `ref_climate_rating` | nullable |
| `wetted_material_id` | FK → `ref_wetted_material` | nullable |
| `body_material_id` | FK → `ref_body_material` | nullable |
| `process_connection_type_id` | FK → `ref_process_connection_type` | nullable |
| `process_connection_size` | text | nullable |
| `cable_entry_type_id` | FK → `ref_cable_entry_type` | nullable |
| `cable_entry_count` | integer | nullable, > 0 |

Наполнение — по опросным листам и каталогам вендоров (бэклог, единый процесс для всех проектов вместе с шаблонами сигналов).

### 4.2. Значения по умолчанию в типах шкафа и коробки

Типы шкафов и коробок хранят заводские значения по умолчанию характеристик (§3.4/§3.5 модели Core). Все поля nullable — NULL означает «не указано в каталоге»:

| Таблица.Поле | Тип / связь | Правило |
|---|---|---|
| `ref_cabinet_type.default_control_system_id` | FK → `ref_control_system` | nullable; система управления по умолчанию для шкафа |
| `ref_cabinet_type.default_ip_rating_id` | FK → `ref_ip_rating` | nullable |
| `ref_cabinet_type.default_ex_marking_id` | FK → `ref_ex_marking` | nullable |
| `ref_junction_box_type.default_ip_rating_id` | FK → `ref_ip_rating` | nullable |
| `ref_junction_box_type.default_ex_marking_id` | FK → `ref_ex_marking` | nullable |

Наполнение — по каталогам вендоров (бэклог, как в 4.1).

## 5. Шаблон сигналов модели (Библиотека)

### 5.1. `ref_device_model_signal`

Библиотечный шаблон сигналов: жёсткий перечень сигналов, которые есть у модели прибора, и реализация по умолчанию. Уставок в шаблоне нет — они индивидуальны для каждого прибора.

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `ref_device_model_id` | FK → `ref_device_model`, ON DELETE CASCADE | NOT NULL |
| `position` | text | NOT NULL; `AI1`, `AO1`, `DI1`, `DO1`… |
| `electrical_implementation_id` | FK → `ref_electrical_implementation` | nullable — реализация по умолчанию |

Ограничение: `(ref_device_model_id, position)` уникально.

## 6. Проектные сущности

### 6.1. `room`

Помещение — уникально для объекта проекта, аналогов в Библиотеке не имеет.

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `project_id` | FK → `project`, ON DELETE CASCADE | NOT NULL |
| `number` | text | NOT NULL |
| `name` | text | NOT NULL; обязательно для заполнения (§4 модели Core) |
| `deck` | text | nullable; задаётся один раз при создании, после создания не изменяется (контроль на уровне приложения) |
| `construction_area` | text | nullable; задаётся один раз при создании, после создания не изменяется (контроль на уровне приложения) |
| `required_ip_rating_id` | FK → `ref_ip_rating` | nullable; NULL — требование не задано |
| `required_ex_marking_id` | FK → `ref_ex_marking` | nullable; NULL — требование не задано |
| `required_climate_rating_id` | FK → `ref_climate_rating` | nullable; NULL — требование не задано |

Ограничение: `(project_id, number)` уникально. Поля требований к среде используются диагностикой (1) — сравнение фактических характеристик узла с требованиями помещения.

### 6.2. `document`

Документ всегда относится к конкретному Проекту. Ссылка на файл (§6 модели Core: «Файл — ссылка на файл, может быть пустым») — на документ без файла опирается конструктор: документ введён в систему, но его содержимое недоступно; это нормальное состояние, не ошибка.

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `project_id` | FK → `project`, ON DELETE CASCADE | NOT NULL |
| `doc_type_id` | FK → `ref_document_type` | NOT NULL |
| `number` | text | NOT NULL |
| `revision` | text | NOT NULL |
| `name` | text | nullable |
| `file_path` | text | nullable; ссылка на файл документа (путь или URL в файловом хранилище); NULL — файл не приложен |

Ограничение: `(project_id, doc_type_id, number, revision)` уникально.

### 6.3. `cabinet`

Шкаф — экземпляр типа в Библиотеке (§3.4 модели Core).

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `project_id` | FK → `project`, ON DELETE CASCADE | NOT NULL |
| `designation` | text | NOT NULL |
| `cabinet_type_id` | FK → `ref_cabinet_type` | nullable; NULL — тип не выбран (черновик) |
| `room_id` | FK → `room` | nullable; NULL — помещение не назначено |
| `control_system_id` | FK → `ref_control_system` | nullable; NULL — наследуется из типа (§4.2); если в типе не задано или тип не назначен — не заполнено; диагностика (2) |
| `ip_rating_id` | FK → `ref_ip_rating` | nullable; NULL — наследуется из типа (§4.2); если в типе не задано или тип не назначен — не заполнено; диагностика (1) |
| `ex_marking_id` | FK → `ref_ex_marking` | nullable; NULL — наследуется из типа (§4.2); если в типе не задано или тип не назначен — не заполнено; диагностика (1) |

Ограничение: `(project_id, designation)` уникально. FK `room_id` — NO ACTION: удаление помещения блокируется, пока на него ссылаются узлы.

Фактическое значение характеристики шкафа: переопределение на экземпляре, если задано; иначе наследование из типа, если тип назначен и значение в типе (§4.2) задано; иначе не заполнено (тип не назначен либо значение в типе NULL). Паттерн единый с прибором (раздел «Рамка»).

### 6.4. `junction_box`

Коробка — экземпляр типа в Библиотеке (§3.5 модели Core).

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `project_id` | FK → `project`, ON DELETE CASCADE | NOT NULL |
| `designation` | text | NOT NULL |
| `junction_box_type_id` | FK → `ref_junction_box_type` | nullable; NULL — тип не выбран (черновик) |
| `room_id` | FK → `room` | nullable |
| `ip_rating_id` | FK → `ref_ip_rating` | nullable; NULL — наследуется из типа (§4.2); если в типе не задано или тип не назначен — не заполнено; диагностика (1) |
| `ex_marking_id` | FK → `ref_ex_marking` | nullable; NULL — наследуется из типа (§4.2); если в типе не задано или тип не назначен — не заполнено; диагностика (1) |

Ограничение: `(project_id, designation)` уникально. FK `room_id` — NO ACTION: удаление помещения блокируется, пока на него ссылаются узлы.

Фактическое значение характеристики коробки: переопределение на экземпляре, если задано; иначе наследование из типа, если тип назначен и значение в типе (§4.2) задано; иначе не заполнено (тип не назначен либо значение в типе NULL). Паттерн единый с прибором (раздел «Рамка»).

## 7. Прибор

### 7.1. `device`

Прибор — экземпляр модели каталога в рамках проекта. Ссылка на модель nullable: прибор может быть создан как черновик (только `tag`), модель назначается позже.

Поля характеристик — переопределения: NULL означает «наследуется из модели»; если в модели не задано — не заполнено. NOT NULL — индивидуальное переопределение. Фактическое значение для диагностики (1) и вывода — переопределение, если задано, иначе значение модели, иначе не заполнено. У прибора-черновика (модель не назначена) NULL — просто не заполнено. Поля параметров процесса, диапазона, закупки, помещения и монтажа — данные экземпляра, не наследуются.

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `project_id` | FK → `project`, ON DELETE CASCADE | NOT NULL |
| `tag` | text | NOT NULL |
| `ref_device_model_id` | FK → `ref_device_model` | nullable; NULL — черновик, модель будет назначена позже |
| `ip_rating_id` | FK → `ref_ip_rating` | nullable; NULL — наследуется из модели; если в модели не задано — не заполнено |
| `ex_marking_id` | FK → `ref_ex_marking` | nullable; NULL — наследуется из модели; если в модели не задано — не заполнено |
| `climate_rating_id` | FK → `ref_climate_rating` | nullable; NULL — наследуется из модели; если в модели не задано — не заполнено |
| `wetted_material_id` | FK → `ref_wetted_material` | nullable; NULL — наследуется из модели; если в модели не задано — не заполнено |
| `body_material_id` | FK → `ref_body_material` | nullable; NULL — наследуется из модели; если в модели не задано — не заполнено |
| `process_connection_type_id` | FK → `ref_process_connection_type` | nullable; NULL — наследуется из модели; если в модели не задано — не заполнено |
| `process_connection_size` | text | nullable; NULL — наследуется из модели; если в модели не задано — не заполнено |
| `cable_entry_type_id` | FK → `ref_cable_entry_type` | nullable; NULL — наследуется из модели; если в модели не задано — не заполнено |
| `cable_entry_count` | integer | nullable, > 0; NULL — наследуется из модели; если в модели не задано — не заполнено |
| `range_min` | numeric | nullable; диапазон измерений прибора, не наследуется |
| `range_max` | numeric | nullable |
| `range_unit_id` | FK → `ref_unit` | nullable |
| `process_medium` | text | nullable; параметр процесса |
| `design_pressure` | numeric | nullable; расчётное давление |
| `design_pressure_unit_id` | FK → `ref_unit` | nullable; единица расчётного давления |
| `design_temperature` | numeric | nullable; расчётная температура |
| `design_temperature_unit_id` | FK → `ref_unit` | nullable; единица расчётной температуры |
| `operating_pressure` | numeric | nullable; рабочее давление |
| `operating_pressure_unit_id` | FK → `ref_unit` | nullable; единица рабочего давления |
| `operating_temperature` | numeric | nullable; рабочая температура |
| `operating_temperature_unit_id` | FK → `ref_unit` | nullable; единица рабочей температуры |
| `process_range_min` | numeric | nullable; диапазон параметра процесса (§3.2) |
| `process_range_max` | numeric | nullable |
| `process_range_unit_id` | FK → `ref_unit` | nullable |
| `purchase_status_id` | FK → `ref_purchase_status` | nullable |
| `purchase_basis` | text | nullable |
| `room_id` | FK → `room` | nullable |
| `mounting_type_id` | FK → `ref_mounting_type` | nullable |
| `mounting_drawing_ref` | text | nullable |
| `created_by` | text | NOT NULL |
| `created_at` | timestamptz | NOT NULL |
| `updated_by` | text | NOT NULL |
| `updated_at` | timestamptz | NOT NULL |

Ограничения: `range_max` ≥ `range_min`, если оба заданы; `process_range_max` ≥ `process_range_min`, если оба заданы. Согласованность «число без единицы» — на уровне приложения.

### 7.2. `device_document`

Связь «прибор ↔ документ» — M:N по типам: прибор может быть привязан к документам разных типов, но **не более одного документа каждого типа** (§6 модели Core: для каждого типа документа к прибору привязывается только один документ).

| Поле | Тип / связь | Правило |
|---|---|---|
| `device_id` | FK → `device`, ON DELETE CASCADE | NOT NULL |
| `document_id` | FK → `document`, ON DELETE CASCADE | NOT NULL; входит в составной FK (см. ниже) |
| `doc_type_id` | — (компонент составного FK, отдельного FK на `ref_document_type` нет) | NOT NULL; согласованность с типом документа обеспечивается составным FK на `document (id, doc_type_id)`; корректность значения типа уже гарантирована FK на `document.doc_type_id` |

PK составной `(device_id, document_id)`.
Ограничения:

- `document (id, doc_type_id)` — уникальное (декларация для цели составного FK);
- `device_document (document_id, doc_type_id)` → `document (id, doc_type_id)`, ON DELETE CASCADE, ON UPDATE NO ACTION: смена типа документа, уже привязанного к прибору, блокируется БД — требуется явное разрешение на уровне приложения (снять привязку либо подтвердить смену типа); поведение зафиксировано, чтобы не всплыло как «почему не сохраняется»;
- `(device_id, doc_type_id)` уникально — один документ каждого типа на прибор; ограничение срабатывает корректно, поскольку тип в привязке совпадает с типом документа по построению;
- принадлежность прибора и документа одному проекту — контроль на уровне приложения (как прежде).

### 7.3. Смена модели прибора

Смена модели прибору допускается в общем случае (§3.3 модели Core); поведение — сверка по позиции:

**Сигналы — сверка по позиции с шаблоном новой модели:**

- позиции, совпадающие в старом составе и новом шаблоне, сохраняются как строки сигналов (id и история не затрагиваются);
- совпадение по коду позиции учитывается только при совместимой роли канала (§3.3 модели Core); при несовместимой роли старая позиция трактуется как удаляемая, а на её место создаётся новая по шаблону — с предупреждением инженеру до подтверждения смены модели, если старая позиция содержала данные.
- для каждого сохранённого сигнала инженер в диалоге решает **по каждому полю** (`electrical_implementation_id`, `setpoint_level_id`, `setpoint_value`, `control_system_id`): **оставить текущее значение** или **сбросить** — сброс реализации означает значение из нового шаблона, сброс уставок и системы управления — очистку (в шаблоне их нет). Ни одно поле не изменяется без явного выбора инженера; умолчаний по очистке нет;
- позиции, отсутствующие в новом шаблоне, — сигналы удаляются (каскадно с кэшем трассировки `segment_signal`); если удаляемые сигналы имели данные, удаление показывается инженеру **до подтверждения** смены модели;
- новые позиции шаблона — сигналы создаются со значениями по умолчанию из нового шаблона (уставки NULL, `control_system_id` NULL).

> Примечание. Пара `setpoint_level_id` + `setpoint_value` — детализация поля модели «Уставки (уровень + значение)»; семантика не меняется, хранение разведено по нормализуемым ссылкам.

**Характеристики прибора:** инженеру показывается диалог со списком переопределённых полей и значениями новой модели; по каждому полю (или одной командой для всех) инженер выбирает: **сохранить переопределение** или **сбросить на значение новой модели**. Выбор фиксируется в `device_override_history`.

**Прочие поля** (диапазон, параметры процесса, закупка, помещение, монтаж) — не затрагиваются.

При сбросе модели в NULL сигналы удаляются (§3.2 модели Core, примечание 1 — «без Модели сигналы не создаются»).

## 8. Сигнал

### 8.1. `signal`

Сигнал — часть прибора. Позиция задаётся шаблоном модели; на приборе не меняется. Поля уставок — ручной ввод, наследования нет (в шаблоне уставок нет).

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `device_id` | FK → `device`, ON DELETE CASCADE | NOT NULL |
| `position` | text | NOT NULL |
| `electrical_implementation_id` | FK → `ref_electrical_implementation` | nullable; NULL — наследуется из шаблона модели; если в шаблоне не задано — не заполнено |
| `setpoint_level_id` | FK → `ref_setpoint_level` | nullable; ручной ввод; NULL — не заполнено |
| `setpoint_value` | numeric | nullable; ручной ввод; NULL — не заполнено (у части сигналов уставки отсутствуют) |
| `target_cabinet_id` | FK → `cabinet` | nullable; шкаф назначения; NULL — черновик; обязательно для маршрутизации, пустота отслеживается диагностикой (3) |
| `control_system_id` | FK → `ref_control_system` | nullable; NULL при автосоздании, заполняется вручную |
| `created_by` | text | NOT NULL |
| `created_at` | timestamptz | NOT NULL |
| `updated_by` | text | NOT NULL |
| `updated_at` | timestamptz | NOT NULL |

Ограничение: `(device_id, position)` уникально.

## 9. Связи

### 9.1. `segment`

Связь (кабель) между двумя узлами: Прибор, Коробка или Шкаф. Заводские параметры марки не дублируются — читаются из `ref_cable_mark`.

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `project_id` | FK → `project`, ON DELETE CASCADE | NOT NULL |
| `index` | text | NOT NULL |
| `address_a_device_id` | FK → `device` | nullable |
| `address_a_junction_box_id` | FK → `junction_box` | nullable |
| `address_a_cabinet_id` | FK → `cabinet` | nullable |
| `address_b_device_id` | FK → `device` | nullable |
| `address_b_junction_box_id` | FK → `junction_box` | nullable |
| `address_b_cabinet_id` | FK → `cabinet` | nullable |
| `cable_mark_id` | FK → `ref_cable_mark` | nullable |
| `length` | numeric | nullable, ≥ 0 |
| `created_by` | text | NOT NULL |
| `created_at` | timestamptz | NOT NULL |
| `updated_by` | text | NOT NULL |
| `updated_at` | timestamptz | NOT NULL |

Ограничения:

- ровно один адрес A заполнен: `CHECK (num_nonnulls(address_a_device_id, address_a_junction_box_id, address_a_cabinet_id) = 1)`;
- ровно один адрес B заполнен: `CHECK (num_nonnulls(address_b_device_id, address_b_junction_box_id, address_b_cabinet_id) = 1)`;
- адрес A и адрес B не совпадают (не тот же прибор / та же коробка / тот же шкаф);
- соединение шкаф–шкаф запрещено (§1 модели Core): не допускается одновременная заполненность `address_a_cabinet_id` и `address_b_cabinet_id` (CHECK);
- оба адреса — в том же проекте, что и Связь (контроль на уровне приложения; проверка через соединение FK, ограничение БД не выносится);
- FK адресов (`address_a_*`, `address_b_*` → `device`/`junction_box`/`cabinet`) — NO ACTION: Связь самостоятельный физический объект, удаление узла-адреса блокируется (409), пока Связь не переназначена.

Перечень соединений (§1 модели Core): прибор–прибор, прибор–коробка, прибор–шкаф, коробка–шкаф; коробка — промежуточный узел маршрута. Соединение коробка–коробка допустимо: коробки — узлы для соединений (§1 модели Core); отдельного ограничения в БД не требует.

### 9.2. `segment_signal`

Связь «сигнал ↔ Связь» — **кэш результатов трассировки**, не механизм ручной привязки. Записи создаются системой после построения маршрута по графу узлов. На участках с параллельными Связями распределение сигналов по кабелям корректируется при выводе документов или вручную в пределах, допускаемых моделью (раздел 5, примечание 2).

| Поле | Тип / связь |
|---|---|
| `signal_id` | FK → `signal`, ON DELETE CASCADE |
| `segment_id` | FK → `segment`, ON DELETE CASCADE |

PK составной `(signal_id, segment_id)`. Дополнительный индекс `(segment_id, signal_id)`.

Занятость жил в кабельном журнале выводится как «занято / свободно»: занято — агрегат `SUM(ref_electrical_implementation.core_count)` по сигналам Связи, свободно — ёмкость марки минус занятое. Резервные (обратные) жилы моделью не предусмотрены (§5) и не хранятся; при необходимости выпуска журнала с резервом — запрос в Core. Диагностика переполнения (4) вычисляется **по участкам (парам узлов)**: сумма требуемых жил сравнивается с суммарной ёмкостью всех параллельных Связей участка — агрегат по отдельной Связи для этого не используется.

## 10. Аудит переопределений

Поля `created_by` / `updated_by` / даты — в `device` и `signal`. История — отдельные таблицы для полей, заполняемых вручную или переопределяемых.

### 10.1. `device_override_history`

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `device_id` | FK → `device`, ON DELETE CASCADE | NOT NULL |
| `field_name` | text | NOT NULL; имя переопределяемого поля |
| `old_value` | text | nullable |
| `new_value` | text | nullable |
| `changed_by` | text | NOT NULL |
| `changed_at` | timestamptz | NOT NULL |

### 10.2. `signal_override_history`

| Поле | Тип / связь | Правило |
|---|---|---|
| `id` | PK | — |
| `signal_id` | FK → `signal`, ON DELETE CASCADE | NOT NULL |
| `field_name` | text | NOT NULL |
| `old_value` | text | nullable |
| `new_value` | text | nullable |
| `changed_by` | text | NOT NULL |
| `changed_at` | timestamptz | NOT NULL |

## 11. Индексы

- Все внешние ключи — индексируются.
- `project.code` — уникальный индекс.
- Составные уникальные индексы: `device (project_id, tag)`, `segment (project_id, index)`, `room (project_id, number)`, `junction_box (project_id, designation)`, `cabinet (project_id, designation)`, `document (project_id, doc_type_id, number, revision)`, `document (id, doc_type_id)` (декларация для составного FK в `device_document`).
- `ref_device_model_signal (ref_device_model_id, position)` — уникальный индекс.
- `ref_cabinet_type.name`, `ref_junction_box_type.name` — уникальные индексы.
- `segment_signal` — PK `(signal_id, segment_id)` + индекс `(segment_id, signal_id)`.

## 12. Открытые вопросы

1. **Переопределение на пустое значение.** NULL означает «наследуется / не заполнено»; отдельный маркер «явно пусто» не требуется. Если потребуется — новое решение.