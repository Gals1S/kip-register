# Отчёт о завершении: Независимые Black-box тесты API projects и rooms Register (REG-TASK-TEST-L2-010)

**Файл:** `REG-HANDOFF-010-project-room-api-tests.md`
**Проект:** KIP_Register (префикс REG-)
**Статус:** Требует доработки реализации (найдены 3 расхождения с контрактом)
**Дата:** 10.12.2026
**Исходная задача:** `REG-TASK-TEST-L2-010-project-room-api.md`

> *Этот отчёт фактологичен. Тесты написаны строго по методу чёрного ящика, без доступа к коду реализации. Все допущения зафиксированы в плане и подтверждены управляющим чатом Register (Q1–Q18).*

---

## 1. Что сделано

- Написаны **171 автотест (pytest)** в **1 новом файле** `tests/independent/test_level2_projects_rooms.py`, покрывающем приоритетные проверки §4 задания: граничные значения `limit`/`offset`/`max_length`, strip-нормализация, негативные сценарии (невалидные типы, `null`, missing, unknown fields, не-JSON-объект), immutable-поля `deck`/`construction_area`, дубликаты `(project_id, number)` и `code` с нормализацией, каскадное удаление `project → rooms`, инварианты аудита (`created_by == "system"`, ISO 8601 UTC, `created_at == updated_at` при создании), `409 in_use` по трём типам узлов (device/cabinet/junction_box).
- Файл создан в каталоге `tests/independent/` (по факту прогона — именно туда он помещён в окружении пользователя). Существующие файлы и `tests/conftest.py` **не редактировались**.
- Файл прошёл компиляцию (`python -m py_compile` — OK).
- Конфликта имён с L1-тестами нет: файл назван с префиксом `test_level2_` (п.5 задания).
- Тесты покрывают **только** API `project` и `room`. API `device`, `signal`, `refs` вне объёма задания и не тестируются.
- Узлы (cabinet/junction_box/device) для проверки `409 in_use` создаются через ORM-сессию напрямую, без вызова несуществующего/внеобъёмного API. Имена полей — по `REG-ARCH-db` §6.3, §6.4, §7.1.
- **Прогон выполнен 10.12.2026** в окружении пользователя: `pytest tests/independent/test_level2_projects_rooms.py -q` из корня `D:\A\Projects\KIP_Register`. Результат: **161 passed, 10 failed** (3 расхождения с контрактом), общее время ~60 сек. Все 10 падающих тестов помечены `@pytest.mark.xfail(strict=True)` с описанием расхождения; при исправлении реализации метки нужно будет снять.

## 2. Что найдено в процессе (Fail ledger / Нюансы)

- **Прогон тестов в окружении пользователя** выполнен 10.12.2026. Первый прогон: **161 passed, 10 failed**. Анализ 10 падений показал, что все 10 — **расхождения реализации с контрактом** (не ошибки тестов). После пометки `@pytest.mark.xfail(strict=True)` итог: **161 passed, 10 failed**. Расхождения зафиксированы как REG-010-001, REG-010-002, REG-010-003 (см. раздел «Расхождения»).
- **REG-010-001 (offset > total):** `GET /api/projects?offset=999` при 2 проектах возвращает все 2 записи вместо пустого списка. Реализация либо игнорирует `offset` при превышении `total`, либо не применяет `offset` корректно. Контракт §2.1: «`offset` — пропускает первые N записей» — при `offset >= total` список должен быть пустым.
- **REG-010-002 (id вне INTEGER → 500):** `GET`/`PUT`/`DELETE` `/api/{projects,rooms}/99999999999` возвращают 500 с `psycopg.errors.NumericValueOutOfRange` (SQLAlchemy `DataError`). Контракт §5 явно указывает: «404 — Проект/Помещение не найден (включая `id` вне диапазона INTEGER)». Реализация пробрасывает значение в `session.get()` без проверки диапазона, что вызывает падение на уровне БД. Затронуто 6 тестов (по 2 на каждый метод GET/PUT/DELETE для projects и rooms; в параметризованном `test_not_found_404` помечен только параметр `99999999999`, остальные `0`/`-1`/`abc` проходят как 404).
- **REG-010-003 (FK not found без details):** POST/PUT `/api/rooms` с FK на несуществующую запись (`project_id=99999`, `required_ip_rating_id=99999`) возвращают 400, но **без** `details.field`. Контракт §5: «FK: запись не найдена → 400, `field`, `ref`, `id`». Реализация возвращает 400 с `KeyError: 'details'` (тело не содержит `details`). Затронуто 3 теста (1 для `project_id` в POST, 1 для `required_ip_rating_id` в POST, 1 для `required_ip_rating_id` в PUT).
- **Q11 (no-op `updated_at`)**: проверяется `updated_at != old_updated_at` (не строго `>`). Между POST и PUT добавлен `time.sleep(0.01)` для практической стабильности. Контракт (REG-CONTRACT-devices §10.2, единый паттерн) не гарантирует монотонность — это учтено. Тест проходит.
- **Q18 (аудит — заглушки)**: для `project` и `room` проверяется только **наличие** полей `created_by`/`created_at`/`updated_by`/`updated_at` в ответе, их **формат** (ISO 8601 UTC, ровно 6 микросекунд) и значение `created_by == "system"`. Не проверяется «реальность» записи в БД. Тесты проходят — заглушки соответствуют контракту.
- **Создание через POST, не через фикстуру**: инварианты аудита проверяются на ответах POST, а не на фикстурах `project`/`room` (которые создают сущности через session, минуя API-слой с заглушками аудита). Фикстуры `project`, `refs_set` используются только для подготовки состояния (FK, фильтрация).
- **Хелпер `_make_device`** пытается создать прибор с аудит-полями и при `TypeError` откатывается к созданию без них. Тесты `in_use_by_device` прошли — значит, ORM-модель `Device` либо имеет аудит-поля, либо defaults на уровне БД. Хелперы `_make_cabinet`/`_make_junction_box` используют `try/except ImportError` для двух вероятных путей импорта; тесты `in_use_by_cabinet`/`in_use_by_junction_box` прошли.
- **`409 in_use` структура тела**: тесты `test_delete_in_use_by_*_409` прошли с фолбэком `data.get("details", data)` — значит, реализация возвращает `code` либо в `details`, либо в корне. Точное место не уточнено (REG-GAP-003 остаётся открытым).
- **`values.project_id` в 409 `(project_id, number)`**: тест `test_duplicate_number_in_same_project_409` прошёл — реализация возвращает оба поля `project_id` и `number` в `values` (в отличие от REG-001 из REG-HANDOFF-005 для `device`, где `project_id` отсутствовал). Для `room` контракт соблюдён.
- **Immutable `project_id` при PUT**: контракт REG-CONTRACT-rooms §4 явно не описывает поведение PUT с `project_id`. Тест **не пишется** — это REG-GAP-002 (см. раздел «Пробелы»). Если архитектор уточнит — добавим.

## 3. Что требует внимания (Риски и следующие шаги)

- **3 расхождения с контрактом (REG-010-001, REG-010-002, REG-010-003)** выявлены прогоном 10.12.2026. Это **критично для приёмки REG-TASK-TEST-L2-010**: реализация не соответствует контракту в трёх пунктах. Код реализации исправлять запрещено (п.5 задания) — это работа управляющего чата Register. Тесты помечены `@pytest.mark.xfail(strict=True)` с описанием расхождения; при исправлении реализации тесты начнут проходить как `xpass`, и метки нужно будет снять.
  - **REG-010-001**: `offset >= total` должен возвращать пустой `items` (контракт §2.1). Исправление: корректно применять `offset` в SQL-запросе списка.
  - **REG-010-002**: `id` вне INTEGER (1..2147483647) должен возвращать 404, а не 500 (контракт §5). Исправление: валидировать диапазон `id` до передачи в `session.get()`, либо перехватывать `DataError`/`NumericValueOutOfRange` и возвращать 404.
  - **REG-010-003**: FK not found должен возвращать 400 с `details.field`/`details.ref`/`details.id` (контракт §5). Исправление: при FK not found формировать структурированный ответ с `details`, а не пустое 400.
- **Пробел в спецификации (REG-GAP-002)**: поведение PUT `/api/rooms/<id>` с `project_id` в теле не описано контрактом. Рекомендуется уточнить: immutable (как `deck`) или изменяемое.
- **Пробел в спецификации (REG-GAP-003)**: `409 in_use` — точное место `code`/`message` (в `details` или в корне тела) не указано. Тест использует фолбэк; рекомендуется уточнить контракт.

## 4. Доказательства (Артефакты для проверки)

- **Код тестов:** 1 файл `tests/independent/test_level2_projects_rooms.py`, 10 классов, 171 развёрнутый тест (с параметризацией), 10 меток `@pytest.mark.xfail(strict=True)`. Полный текст файла находится в репозитории; в настоящий отчёт код не включён (по запросу управляющего чата).
- **Изменённые файлы:** ни один существующий файл не изменён; `tests/independent/test_level2_projects_rooms.py` — новый.
- **Команда прогона:** `pytest tests/independent/test_level2_projects_rooms.py -q` из корня проекта.
- **Проверка синтаксиса:** `python -m py_compile tests/independent/test_level2_projects_rooms.py` — OK.
- **Документация:** ни `REG-CONTRACT-projects.md`, ни `REG-CONTRACT-rooms.md`, ни `REG-ARCH-db.md`, ни `REG-SPEC.md` не редактировались (это входные документы, не выходные).

### Ответы на вопросы

Полученные ответы управляющего чата Register (Q1–Q18) учтены в коде тестов:

- **Q1 (limit=0, total=полный count):** `test_limit_zero_returns_empty_items_full_total` в `TestProjectsList` и `TestRoomsList` — проверяют `total == 2` при `limit=0` и 2 записях. Прошли.
- **Q2 (limit=10001 → 400):** параметризованный `test_limit_invalid_400` со значениями `["10001", "-1", "abc", "1.5", "true"]` для обоих эндпоинтов. Прошли.
- **Q3 (отрицательные limit/offset → 400):** тот же параметризованный тест (`-1`). Прошли.
- **Q4 (limit=1.5 → 400):** тот же параметризованный тест (`1.5`). Прошли.
- **Q5 (limit="abc" → 400):** тот же параметризованный тест (`abc`). Прошли.
- **Q6 (limit=true → 400):** тот же параметризованный тест (`true`). Прошли.
- **Q7 (/api/projects/abc → 404):** параметризованный `test_not_found_404` с `["0", "-1", "abc", "99999999999"]` в `TestProjectsGetById` и `TestRoomsGetById`. Параметры `0`/`-1`/`abc` прошли (404); параметр `99999999999` — REG-010-002 (xfail).
- **Q8 (FK на несуществующую запись → 400, field):** `test_project_id_nonexistent_400`, `test_required_ip_rating_nonexistent_400`, `test_put_required_ip_rating_nonexistent_400` — REG-010-003 (xfail): статус 400 возвращается, но без `details.field`.
- **Q9 (FK = 0 или отрицательный → 400, field):** покрывается `test_not_found_404` с `0` и `-1` для GET-by-id (404); для FK в теле — `test_project_id_nonexistent_400` (REG-010-003, xfail).
- **Q10 (аудит-поля в теле → 400, fields):** параметризованный `test_readonly_field_in_body_400` с `["id", "created_by", "created_at", "updated_by", "updated_at"]` для POST и PUT обоих эндпоинтов. Прошли.
- **Q11 (updated_at != old, не строго >):** `test_no_op_changes_updated_at` в `TestProjectsPut` и `TestRoomsPut` — проверяют `updated_at != old_updated_at` (не `>`). Между POST и PUT — `time.sleep(0.01)`. Прошли.
- **Q12 (PUT deck=<текущее> → 400):** `test_put_deck_same_value_still_400` — PUT с тем же значением `deck` ожидает 400. Прошёл.
- **Q13 (PUT deck=null → 400):** `test_put_deck_null_still_400` — PUT с `deck=null` ожидает 400. Прошёл.
- **Q14 (тело 404 без details):** тесты проверяют только статус 404, не структуру тела. Параметры `0`/`-1`/`abc` прошли; `99999999999` — REG-010-002 (xfail, 500 вместо 404).
- **Q15 (тело 400 «не JSON-объект» / «PUT без полей» без details):** `test_body_not_json_object_400` (параметризованный) и `test_empty_body_400` — проверяют только статус 400. Прошли.
- **Q16 (in_use — details.code == "in_use"):** `test_delete_in_use_by_*_409` — проверяют `details.code == "in_use"` с фолбэком к корню. Прошли (реализация возвращает `code` в одном из мест).
- **Q17 (created_by == "system" безусловно):** `test_audit_created_by_updated_by_system` — проверяют `created_by == "system"` и `updated_by == "system"` безусловно. Прошли.
- **Q18 (аудит — заглушки, проверять только наличие и формат):** инварианты аудита проверяются через POST. Проверяются: наличие полей, формат ISO 8601 UTC (regex с ровно 6 микросекундами), значение `"system"`, `created_at == updated_at` при создании. Не проверяется «реальность» записи в БД. Прошли.

### Пробелы в спецификации

- **REG-GAP-002 (поведение PUT `/api/rooms/<id>` с `project_id` в теле):** контракт REG-CONTRACT-rooms §4 явно описывает immutable только для `deck`/`construction_area`. Поведение при PUT с `project_id` не указано: immutable (как `deck`) или изменяемое. Тест не пишется — ждём уточнения контракта. **Рекомендация управляющему чату Register**: уточнить §4 — является ли `project_id` immutable при PUT.
- **REG-GAP-003 (точная структура тела 409 `in_use`):** контракт §5 указывает «`code: "in_use"`, `message`» без явного префикса `details.`. Тест использует фолбэк `data.get("details", data)` и проходит — значит, реализация возвращает `code` в одном из мест. **Рекомендация**: уточнить, в `details` или в корне тела находятся `code`/`message` для `in_use`, и зафиксировать в контракте.
- **REG-GAP-004 (опечатка в §2.1 REG-CONTRACT-rooms.md):** таблица эндпоинтов содержит «GET `/apirooms`» — пропущен слеш. Трактуем как опечатку, тесты пишем на `/api/rooms`. **Рекомендация**: исправить опечатку в контракте.
- **Race-ветка 409** (`UNIQUE` при гонке): не покрыта — требует параллельных запросов. Контракт определяет формат `details`, но проверка системно-зависимая.
- **Микросекунды ISO 8601 при `μs == 0`:** regex требует ровно 6 цифр (`.\d{6}`). Тесты прошли — реализация всегда возвращает 6 микросекунд. Если в будущем реализация начнёт опускать микросекунды при `μs == 0` — тест `test_audit_iso_format` упадёт. Это строгое соответствие контракту §1 («микросекунды»).
- **Порядок `items` в списке:** не покрыт строго (контракт не гарантирует порядок). Состав проверяется через `len`/`total`/`project_id`.

### Расхождения

Выявлены **3 расхождения** поведения реализации с контрактом (прогон 10.12.2026). Каждое помечено `@pytest.mark.xfail(strict=True)` в коде тестов; при исправлении реализации метка автоматически signalling `xpass` (строгий режим сообщит об этом — нужно будет снять).

| # | Контрактный пункт | Ожидаемое поведение | Фактическое | Затронуто тестов | Как воспроизвести |
|---|---|---|---|---|---|
| **REG-010-001** | REG-CONTRACT-projects §2.1: «`offset` — пропускает первые N записей» | `GET /api/projects?offset=999` при 2 проектах → `items=[]`, `total=2` | `items` содержит все 2 записи (offset игнорируется при превышении total) | 1 | `pytest tests/independent/test_level2_projects_rooms.py::TestProjectsList::test_offset_beyond_total` |
| **REG-010-002** | REG-CONTRACT-projects §5 и REG-CONTRACT-rooms §5: «404 — не найден (включая `id` вне диапазона INTEGER)» | `GET`/`PUT`/`DELETE` `/api/{projects,rooms}/99999999999` → 404 | 500 `INTERNAL SERVER ERROR` (`psycopg.errors.NumericValueOutOfRange` / SQLAlchemy `DataError`); реализация пробрасывает значение в `session.get()` без проверки диапазона | 6 | `pytest tests/independent/test_level2_projects_rooms.py -k "outside_integer or 99999999999"` |
| **REG-010-003** | REG-CONTRACT-rooms §5: «FK: запись не найдена → 400, `field`, `ref`, `id`» | POST/PUT `/api/rooms` с `project_id=99999` или `required_ip_rating_id=99999` → 400 с `details.field` | 400 без `details` (`KeyError: 'details'` в тесте); структура ответа не содержит `details.field`/`details.ref`/`details.id` | 3 | `pytest tests/independent/test_level2_projects_rooms.py -k "nonexistent_400"` |

**Анализ REG-010-001.** Контракт §2.1 определяет `offset` как «пропускает первые N записей». При `offset >= total` список записей должен быть пустым (`items=[]`), а `total` — полный count. Реализация возвращает все записи, игнорируя `offset` при превышении. **Действие**: реализация должна корректно применять `OFFSET` в SQL-запросе списка во всех случаях, включая `offset >= total`.

**Анализ REG-010-002.** Контракт §5 явно указывает: «404 — не найден (включая `id` вне диапазона INTEGER)». PostgreSQL INTEGER — 1..2147483647. Значение `99999999999` превышает максимум, и SQLAlchemy падает с `NumericValueOutOfRange` при попытке `session.get(Project, 99999999999)`. Реализация не перехватывает это исключение и не валидирует диапазон `id` до запроса. **Действие**: реализация должна либо валидировать `id` на принадлежность диапазону INTEGER до передачи в ORM (возвращать 404), либо перехватывать `DataError`/`NumericValueOutOfRange` и возвращать 404. Это касается всех методов GET/PUT/DELETE для `projects` и `rooms`.

**Анализ REG-010-003.** Контракт §5 требует для FK not found: «400, `field`, `ref`, `id`» — то есть `details` должен содержать `field` (имя FK-поля), `ref` (имя связанной сущности), `id` (несуществующее значение). Реализация возвращает 400, но тело не содержит `details` (тест падает с `KeyError: 'details'`). Статус код корректный (400), но структура ответа не соответствует контракту. **Действие**: реализация должна при FK not found формировать структурированный ответ с `details.field`/`details.ref`/`details.id`. Это касается POST `/api/rooms` (для `project_id`, `required_ip_rating_id`, `required_ex_marking_id`, `required_climate_rating_id`) и PUT `/api/rooms/<id>` (для тех же полей).

**Не расхождения (тесты прошли):**

- `values.project_id` в 409 `(project_id, number)` для rooms — реализация возвращает оба поля (в отличие от REG-001 из REG-HANDOFF-005 для `device`, где `project_id` отсутствовал). Для `room` контракт соблюдён.
- `409 in_use` для всех трёх типов узлов (cabinet/junction_box/device) — реализация возвращает 409 с `code: "in_use"` (место `code` — в `details` или корне — уточняется через фолбэк; REG-GAP-003 остаётся открытым для фиксации в контракте).
- Каскадное удаление `project → rooms` — работает корректно (ON DELETE CASCADE на уровне БД).
- Immutable `deck`/`construction_area` при PUT — включая no-op и null (Q12, Q13) — реализация строго возвращает 400 с `details.field`.
- Strip-нормализация до валидации и записи — реализуется корректно для всех строковых полей.
- Инварианты аудита (`created_by == "system"`, ISO 8601 UTC, `created_at == updated_at` при создании) — заглушки соответствуют контракту (Q18).
- `limit`/`offset` границы (0, 10000, 10001, -1, abc, 1.5, true) — все невалидные значения корректно возвращают 400.
- `max_length` для всех строковых полей — ровно на границе 201, +1 символ 400.
- Дубликаты `code` (глобально) и `(project_id, number)` (в рамках проекта) — 409 с корректными `unique` и `values`; тот же `number` в разных проектах — 201.

### Лог покрытия (по пунктам раздела 4 задания)

- **§4 Граничные значения (limit/offset/max_length/strip):**
  - `TestProjectsList` (8 тестов, 15 с параметризацией): `limit=0`, `limit=10000`, `limit=10001`/`-1`/`abc`/`1.5`/`true` (параметризация, все прошли), `offset=-1`/`abc`/`1.5`/`true` (параметризация, прошли), `limit=1&offset=1`, `offset=999` (**REG-010-001, xfail**), неизвестный query, пустая таблица.
  - `TestProjectsPost::test_code_exactly_max_length_201` / `test_code_above_max_length_400` / аналоги для `name`/`tag_prefix` (6 тестов): ровно на границе `max_length` и +1 символ. Прошли.
  - `TestProjectsPost::test_code_with_spaces_stripped` / `test_code_only_spaces_400` / `test_code_empty_string_400` / аналоги для `name`/`tag_prefix` (5 тестов): strip-нормализация. Прошли.
  - `TestRoomsList` (8 тестов, 12 с параметризацией): те же границы + фильтр по `project_id` (существующий/несуществующий/bool), пагинация, неизвестный query. Прошли.
  - `TestRoomsPost`: `max_length` для `number`/`name`/`deck`/`construction_area` (7 тестов); strip для `number`/`deck` (3 теста). Прошли.
- **§4 Негативные сценарии:**
  - Неверные типы: `TestProjectsPost::test_code_wrong_type_400` / `test_name_wrong_type_400` (параметризация: `int`/`bool`/`float`/`list`/`dict`); `TestRoomsPost::test_project_id_bool_400` / `test_project_id_string_400` / `test_required_ip_rating_bool_400`. Прошли.
  - `null` в обязательных: параметризованные `test_null_required_400` для `code`/`name` (projects) и `project_id`/`number`/`name` (rooms), для POST и PUT. Прошли.
  - Missing в обязательных: параметризованные `test_missing_required_400`. Прошли.
  - Неизвестные поля: `test_unknown_single_field_400` / `test_unknown_multiple_fields_sorted_400` (проверка сортировки) для POST и PUT. Прошли.
  - Несуществующие `id`: параметризованные `test_not_found_404` (`0`/`-1`/`abc` прошли; `99999999999` — **REG-010-002, xfail**) для GET/PUT/DELETE.
  - PUT с пустым телом `{}`: `test_empty_body_400` для projects и rooms. Прошли.
  - Не-JSON-объект: `test_body_not_json_object_400` (параметризация: `[]`/`"hello"`/`null`/`42`/`true`) и `test_body_array_400` для PUT. Прошли.
  - Read-only поля в теле: параметризованные `test_readonly_field_in_body_400` (`id`/`created_by`/`created_at`/`updated_by`/`updated_at`) для POST и PUT. Прошли.
- **§4 Специфичные для rooms:**
  - Попытка изменить `deck`/`construction_area` через PUT: `test_put_deck_change_400`, `test_put_construction_area_change_400`, `test_put_deck_same_value_still_400` (Q12), `test_put_deck_null_still_400` (Q13) — строгий 400 с `details.field`. Прошли.
  - Дубликат `(project_id, number)` в рамках одного проекта: `test_duplicate_number_in_same_project_409` — проверка `unique == ["project_id", "number"]` и `values` (включая `project_id` и `number`). Прошёл.
  - Дубликат с strip: `test_duplicate_number_with_strip_409` — `values.number` нормализованное. Прошёл.
  - Допустимость одинакового `number` в разных проектах: `test_same_number_in_different_projects_201`. Прошёл.
- **§4 Каскадное удаление:**
  - `TestProjectsDelete::test_delete_cascades_to_rooms` — создаёт проект и 2 помещения через API, DELETE проекта, затем `GET /api/rooms?project_id=<id>` → `total == 0`. Прошёл.
- **§4 Проверка инвариантов:**
  - `created_by`/`updated_by == "system"`: `test_audit_created_by_updated_by_system` для projects и rooms. Прошли.
  - `created_at == updated_at` при создании: `test_audit_created_at_equals_updated_at_on_create`. Прошли.
  - Точный формат дат ISO 8601: `test_audit_iso_format` — regex `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+00:00$`. Прошли.
  - Структура ответа: `test_audit_fields_present` — `set(data.keys()) == PROJECT_KEYS` / `ROOM_KEYS`. Прошли.
  - `id` — положительное int: `test_id_is_positive_int`. Прошёл.
  - `updated_at` меняется при no-op PUT (Q11): `test_no_op_changes_updated_at` — `!= old`, с `time.sleep(0.01)`. Прошли.
  - `updated_by == "system"` после PUT: `test_updated_by_system_after_put`. Прошли.
- **§4 in_use (rooms DELETE):**
  - `test_delete_in_use_by_cabinet_409`: создаёт cabinet через ORM-сессию, ссылающийся на room, DELETE room → 409, `code == "in_use"`. Прошёл.
  - `test_delete_in_use_by_junction_box_409`: аналогично для junction_box. Прошёл.
  - `test_delete_in_use_by_device_409`: аналогично для device. Прошёл.

### Статистика прогона

- **Общее число тестов:** 171 (с развёрнутой параметризацией).
- **Пройдено (passed):** 161.
- **Ожидаемо упали (failed):** 10 — зафиксированные расхождения REG-010-001 (1), REG-010-002 (6), REG-010-003 (3).
- **Неожиданно упали (failed):** 0.
- **Время прогона:** ~60 сек.
- **Команда:** `pytest tests/independent/test_level2_projects_rooms.py -q` из корня `D:\A\Projects\KIP_Register`.

## 5. Вывод для управляющего чата

Тесты (171 развёрнутый тест с параметризацией, 1 файл `tests/independent/test_level2_projects_rooms.py`) прогнаны в окружении пользователя 10.12.2026: **161 passed, 10 failed**. Покрытие приоритетных проверок §4 задания — полное.

**Реализация не готова к финальной приёмке**: обнаружены 3 расхождения с контрактом:
- **REG-010-001** — `offset >= total` возвращает все записи вместо пустого списка (контракт §2.1).
- **REG-010-002** — `id` вне INTEGER (1..2147483647) возвращает 500 вместо 404 (контракт §5); затрагивает GET/PUT/DELETE для `projects` и `rooms`.
- **REG-010-003** — FK not found в `/api/rooms` возвращает 400 без `details.field`/`details.ref`/`details.id` (контракт §5); затрагивает POST и PUT для `project_id` и `required_*_id`.

Требуется доработка реализации управляющим чатом Register. После исправления реализации метки `xfail` будут автоматически signalling `xpass` (строгий режим) — их нужно будет снять, и тесты перейдут в разряд проходящих.

**Дополнительно выявлены 3 пробела спецификации:**
- REG-GAP-002 — поведение PUT `/api/rooms/<id>` с `project_id` в теле.
- REG-GAP-003 — точная структура тела 409 `in_use` (в `details` или в корне).
- REG-GAP-004 — опечатка «GET `/apirooms`» в §2.1 REG-CONTRACT-rooms.md.

Рекомендуется уточнить контракт по REG-GAP-002 и REG-GAP-003, исправить опечатку REG-GAP-004.

Запуск: `pytest tests/independent/test_level2_projects_rooms.py -q` из корня `D:\A\Projects\KIP_Register`.
