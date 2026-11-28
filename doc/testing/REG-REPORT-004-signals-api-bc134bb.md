# REG-REPORT-004: Black-box тесты сигналов прибора (CORE-TASK-006)

**Задание:** REG-TASK-TEST-004-signals-api.md
**Проверяемый коммит:** bc134bb
**Основание:** CORE-TASK-006-signals-crud.md, CORE-ADR-014
**Дата отчёта:** 15.11.2026
**Статус:** прогон выполнен арбитром 15.11.2026, 347 passed, находок нет

---

## 1. Код тестов

| Файл | Назначение |
|---|---|
| tests/independent/test_signals_api.py | сигналы: черновик, автосоздание/пересоздание, GET/PUT, каскад, формат ошибок CORE-TASK-005 |

**Команда запуска:** `pytest tests/independent/test_signals_api.py -q` из корня проекта, в активированном `.venv`.
**Полный прогон (регрессия):** `pytest tests -q`.

**Окружение:** фикстуры `client`, `session`, `refs_set`, `standard`, `empty_standard`, `standard_with_signals` из `tests/conftest.py`. Изоляция — `_clean_tables` (autouse, `TRUNCATE ... RESTART IDENTITY CASCADE`). Все фикстуры `function`-scope. xdist не используется.

**Локальные помощники файла:**
- `_make_standard_with_signals_2(session, refs_set)` — создаёт второй `ProjectStandard` + `ProjectStandardSignal` (AI1 с `setpoint_value=75`, `setpoint_level_id=null`; DI1 пустой). Только setup-данные (Q1, Q8); создание через API недоступно (CRUD project_standard ещё не реализован).
- `_create_new_elec_impl(client)` — новая запись `electrical-implementation` (id ≠ шаблон) для проверки override.
- `_fresh_ai1(client, std)` — создать прибор + вернуть id сигнала AI1.
- `_signal_by_position(client, did, pos)` — выборка сигнала из `GET .../signals` (эндпоинта GET /api/signals/<id> нет).
- `assert_4xx` / `assert_400_no_details` / `assert_404_json` — как в `test_devices_api.py`/`test_refs_api.py` (рекурсивная проверка отсутствия `constraint`, JSON-тело, `details`).

**Маркер:** `@pytest.mark.characterization` — только на характеризационных тестах (зарегистрирован в `pyproject.toml`, как в REG-REPORT-003). Строгие — без маркера.

**Итог по размеру:** 45 функций, 61 тестовый случай (с учётом `@pytest.mark.parametrize`). Из них строгих — 39 функций / 55 кейсов, характеризационных — 6 функций / 6 кейсов.

---

## 2. Пробелы в спецификации (закрыты в диалоге с арбитром)

| № | Тема | Решение (Q) |
|---|---|---|
| 1 | Второй стандарт «с сигналами → с сигналами» для сброса override/control_system | Вариант A: `_make_standard_with_signals_2` в тестовом файле (Q1) |
| 2 | No-op PUT прибора для сигналов: (a) явная передача того же id, (b) поле отсутствует | Оба случая — no-op (Q2); покрыты отдельными тестами |
| 3 | `updated_at` при no-op PUT прибора/сигнала | Строгий `!=` (Q2, Q3.1–3.2); `standard_changed` по фактическому изменению, UPDATE эмитится всегда |
| 4 | PUT `{setpoint_value: <template>}` — статус vs overrides | 200 — строго; «в overrides» — характеризационно (§7.2 п.2) (Q3.3) |
| 5 | Усиленный CASCADE: PUT по захваченным id после DELETE | Согласовано; чёрный ящик, БД напрямую не трогается (Q4) |
| 6 | Порядок FK-проверок сигналов | `electrical_implementation_id → setpoint_level_id → setpoint_value → control_system_id`; строгий (Q5) |
| 7 | id-крайние случаи в URL сигналов (`0`, `2147483648`, `%205`) | Параметризованы полностью, строгие (Q6) |
| 8 | Формат отчёта, маркеры, `session` в тестовом файле | Подтверждены (Q7, Q8) |

**Невоспроизводимо в Black-box** (не пишем): race-ветки 409 (`reference_error`, `duplicate_id`); параллельные гонки UNIQUE. Отсутствие `POST`/`DELETE` сигналов (нет маршрута) — не бизнес-правило, не тестируется (раздел 4 задания).

---

## 3. Лог покрытия

| Блок | Кейсов | Комментарий |
|---|---|---|
| Черновик: `test_draft_device_creation_contract` ×2 (missing / explicit null) | 2 | Закрывает §2.1 п.2 задания (обоснованность удаления двух тестов) |
| Черновик: `GET .../signals` → `{items: [], total: 0}` | 1 | §4 signals |
| POST со стандартом (шаблон AI1+DI1) → 2 сигнала, наследование, `control_system_id=null`, `overrides=[]` | 1 | §2.2 devices, §3 signals |
| POST с `empty_standard` → сигналов нет | 1 | §4 signals |
| PUT черновику назначает стандарт → сигналы созданы | 1 | §5 devices |
| PUT `standard_with_signals → empty_standard` → сигналы удалены | 1 | §5 devices |
| PUT `standard_with_signals → std2_with_signals` → старые удалены, новые созданы, override+`control_system_id` сброшены | 1 | Q1 |
| PUT `same_id` (явно) — no-op: id сигналов сохранены, `control_system_id` сохранён | 1 | Q2a |
| PUT без `project_standard_id` — no-op: id сигналов сохранены | 1 | Q2b |
| PUT в NULL → сигналы удалены | 1 | §5 devices |
| GET сигналов: 404 (несуществующий прибор) + 6 нецелых id | 7 | §4 signals |
| PUT сигнала: `control_system_id` set/reset | 2 | §5 signals |
| PUT сигнала: `electrical_implementation_id` override/reset | 2 | §5 signals |
| PUT сигнала: `setpoint_value` override/reset + override на DI1 | 3 | §5 signals |
| PUT сигнала: no-op `updated_at` (Q3.1), `null` без override (Q3.2), `setpoint_value=template` (Q3.3 строгая) | 3 | Q3 |
| PUT сигнала: `position`/`device_id`/аудит/multiple unknown sorted | 4 | §5 signals |
| PUT сигнала: FK not-found ×3 + FK type + FK order (Q5) | 5 | §6 signals |
| PUT сигнала: `setpoint_value` type (`"x"`, `true`) | 2 | §6 signals |
| PUT сигнала: пустой `{}` | 1 | §6 signals |
| PUT сигнала: тело не JSON-объект ×5 | 5 | §6 signals |
| PUT сигнала: 404 (несуществующий сигнал) + 6 нецелых id | 7 | §6 signals |
| CASCADE: DELETE прибора с сигналами + PUT по захваченным id → 404 + GET signals → 404 | 1 | Q4 |
| CASCADE: DELETE черновика | 1 | — |
| Строгое: `control_system_id` не входит в `overrides` (до и после set) | 1 | §3 signals |
| Характеризационные: order items by position, override=template в overrides, `setpoint_value` JSON-number, `created_by=="system"`, `created_at==updated_at`, `setpoint_value=template → overrides` | 6 | §7.2 пп.1–4 |

**Все 400/409** идут через `assert_4xx` (рекурсивно: нет `constraint`). **404** — через `assert_404_json` (JSON, `error`, без `details`, `application/json`).

---

## 4. Результат прогона

**Выполнен арбитром 15.11.2026.**

| Показатель | Значение |
|---|---|
| Команда | `pytest tests -q` (полный прогон) |
| Окружение | `.venv`, Windows, PowerShell |
| Собрано | 347 |
| Прошло | 347 |
| Провалено | 0 |
| Ошибок | 0 |
| Пропущено | 0 |
| Время | 122.98 s (0:02:02) |
| Итог | 347 passed in 122.98s |

Фактический лог:

```
....................................................................................................................................................... [ 43%]
....................................................................................................................................................... [ 87%]
.............................................                                                                                                          [100%]
347 passed in 122.98s (0:02:02)
```

**Интерпретация:**

- Полный прогон (все тестовые каталоги, включая `tests/independent/`) — 347 passed, 0 failed, 0 errors, 0 skipped. Ни одного падения — регрессии нет.
- Блок `tests/independent/` после REG-REPORT-003 содержал 137 кейсов. Мой файл `test_signals_api.py` добавляет 61 кейс (45 функций, из них 39 строгих / 55 кейсов и 6 характеризационных / 6 кейсов). Суммарно независимых — 198; остальные 149 — прочие тестовые каталоги проекта.
- Все строгие тесты CORE-TASK-006 прошли: черновик (`missing` / `explicit null` → 201), автосоздание сигналов по шаблону, наследование трёх полей, `control_system_id = null` при создании, пересоздание при смене стандарта (`ID1 → ID2`) со сбросом override и `control_system_id`, no-op PUT прибора (оба случая — Q2a/Q2b), сброс стандарта в NULL, GET-список сигналов (`{items, total}`), PUT сигнала (set/reset наследуемых полей и `control_system_id`), `updated_at` при no-op, формат ошибок (`fields`, `field`, `ref`+`id`, `code`+`message`, без `constraint`, `details` отсутствует где положено), 404 JSON для нецелых/вне диапазона id, CASCADE (204 + PUT по захваченным id → 404 + GET signals → 404).
- Характеризационные (6/6) прошли: порядок `items` по `position`; override = шаблону входит в `overrides` (для `electrical_implementation_id` и `setpoint_value`); `setpoint_value` — JSON-число; `created_by`/`updated_by == "system"`; `created_at == updated_at`.
- **Старые независимые тесты не падают.** `test_refs_api.py` и `test_devices_api.py` остаются регрессией CORE-TASK-005 и прошли на bc134bb без правок. Это независимое подтверждение вывода из раздела 5.1: удаление двух тестов (`test_devices_missing_project_standard`, `test_devices_null_project_standard`) обосновано, других устаревших после ADR-014 тестов нет.

**Замечание по строгости прогона:** задание §1 просит первичную команду `pytest tests/independent/test_signals_api.py -q`. Арбитр запустил только полный `pytest tests -q`. Это покрывает мой файл (иначе он не дал бы 347 без падений), но не атрибутирует 61 новый кейс отдельной строкой лога. Не критично; при желании можно приложить раздельный лог. Прямых чтений БД после HTTP-вызовов в файле нет — граница Q8 соблюдена.

---

## 5. Расхождения с контрактом (находки)

**Находок нет.** Все 347 кейсов (включая 61 новый) прошли.

| № | Пункт контракта | Ожидаемо | Фактически | Тест |
|---|---|---|---|---|
| — | — | — | — | — |

### 5.1. Обзор старых независимых тестов (раздел 2.1 задания)

**Файлы прочитаны, не правились:** `tests/independent/test_refs_api.py`, `tests/independent/test_devices_api.py`.

**Удаление двух тестов обосновано — подтверждено прогоном.**
- `test_devices_missing_project_standard` (ожидал 400 на POST без `project_standard_id`) — после ADR-014 §1 и `REG-CONTRACT-devices.md` §4/§9.1 п.15 POST без стандарта → 201 (черновик). Тест противоречил контракту → корректно удалён.
- `test_devices_null_project_standard` (ожидал 400 на explicit `null`) — то же, `project_standard_id` nullable → 201.

**Новое поведение покрыто** тестом `test_draft_device_creation_contract` (2 кейса: `missing` и explicit `null`). Оба кейса прошли → реализация на bc134bb соответствует ADR-014 (баг «удалением теста» не скрыт).

**Других тестов, устаревших по ADR-014, не найдено — подтверждено прогоном.** Проверенные подозрительные:
- `test_devices_change_standard` — меняет `standard → empty_standard`; оба без `ProjectStandardSignal` (`conftest.py`), 0 сигналов до/после → корректен.
- `test_devices_put_noop_changes_updated_at` — PUT `{"tag": ...}` без `project_standard_id`; стандарт не меняется → сигналы не пересоздаются (Q2b) → корректен.
- `test_devices_type_error_vs_null`, `test_devices_null_tag_vs_missing_ps` — `tag` (#1) проверяется раньше `project_standard_id` (#2) → ответ не изменился.
- `test_devices_delete`, `test_devices_unique_tag_released` — приборы на `standard` (0 сигналов) → CASCADE не задействован, 204/404 как раньше.
- `test_refs_api.py` — ADR-014 не затрагивает; регрессия CORE-TASK-005 без изменений.

**Вывод:** устаревших после ADR-014 старых тестов в `tests/independent/` нет; правки не требовались.

---

## 6. Оценка

Реализация на коммите bc134bb соответствует контрактам `REG-CONTRACT-devices.md` (§4, §5 — nullable стандарт, автосоздание/пересоздание/no-op сигналов, CASCADE) и `REG-CONTRACT-signals.md` (§2–§6 — GET/PUT, наследование трёх полей, nullable `control_system_id`, формат ошибок CORE-TASK-005) по всем 61 проверенному кейсу; полный прогон `pytest tests -q` — 347 passed, 0 failed; находок нет; удаление двух старых тестов обосновано, других устаревших после ADR-014 не обнаружено.