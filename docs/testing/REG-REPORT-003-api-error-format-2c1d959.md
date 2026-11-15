# REG-REPORT-003: Black-box тесты формата ошибок API

**Задание:** REG-TASK-TEST-003-api-error-format.md
**Проверяемый коммит:** 2c1d959
**Основание:** CORE-TASK-005-api-error-format.md
**Дата отчёта:** 15.11.2026
**Статус:** прогон выполнен арбитром, 137 passed, находок нет

---

## 1. Код тестов

| Файл | Назначение |
|---|---|
| tests/independent/test_refs_api.py | справочники: metadata, CRUD, пагинация, 404/overflow, unknown, missing/null/type, FK, CHECK, in_use, UNIQUE, strip, body-not-JSON, характеризационные |
| tests/independent/test_devices_api.py | приборы: CRUD, пагинация, 404/overflow, наследование, override/reset/смена стандарта, CHECK range_error, UNIQUE tag, FK, missing/null/type, unknown, numeric, strip, body-not-JSON, характеризационные |

**Команда запуска:** `pytest tests/independent -q` из корня проекта, в активированном `.venv`.

**Окружение:** фикстуры `client`, `session`, `refs_set`, `standard`, `empty_standard` из `tests/conftest.py`. Изоляция — `_clean_tables` (autouse, `TRUNCATE ... RESTART IDENTITY CASCADE`). Все фикстуры — `function`-scope. xdist не используется.

**Маркер:** `@pytest.mark.characterization` — только на характеризационных тестах (зарегистрирован в `pyproject.toml`); строгие — без маркера.

**Вспомогательные проверки в тестах:**
- `assert_4xx(response, status)` — статус + JSON с ключом `error` + рекурсивная проверка отсутствия ключа `constraint` (П.2);
- `assert_400_no_details(response)` — 400 без `details`;
- `assert_404_json(response)` — 404, JSON, `error`, без `details`, `application/json` в `Content-Type`;
- `_assert_iso_utc(value)` — `T`, `+00:00`, `datetime.fromisoformat`.

---

## 2. Пробелы в спецификации (закрыты в диалоге с арбитром)

| № | Тема | Решение |
|---|---|---|
| 1 | `created_by`/`updated_by == "system"` (devices §8 vs §9.2 п.11) | Строго «строка, не null»; `"system"` — характеризационно (Q1) |
| 2 | Тело не JSON-объект в devices (§6 не содержит строки) | Общее правило: 400 JSON без `details` (Q2) |
| 3 | FK не-int/bool в devices (§6 слитная строка) | Только `field`; int-но-нет — `field`+`ref`+`id` (Q3) |
| 4 | PUT unknown vs пустой набор | Порядок строгий: unknown раньше; без `details` — только `{}` (Q4) |
| 5 | CHECK `range_error` — переданные поля vs итоговая строка | По итоговой строке БД после INSERT/UPDATE (Q5) |
| 6 | `GET /api/refs` — глубина проверки | Структура строго; имена/`max_length`/порядок не сверять (Q6) |
| 7 | Uniqueness + strip (refs) | По нормализованному; `values` — нормализованное (Q7) |
| 8 | Контракт `refs_set` | `dict[str,int]` url→id, 18 записей, `refs_set["ip-rating"]` (Q8) |
| 9 | Нецелый `id` в пути | Все → 404 JSON без `details`; `Content-Type` — `"application/json" in ...` (Q9) |
| 10 | Порядок FK-проверок при нескольких невалидных | По порядку полей контракта; первый нарушенный; PUT — тот же (Q10) |
| 11 | missing/null/type — фазы vs единый проход | Единый проход по полям; missing→null→type на каждом; unknown — предварительно (Q11) |
| 12 | Невалидный JSON / чужой `Content-Type` | Все 5 сценариев → 400 JSON без `details`; без 415/HTML (Q12) |
| 13 | Uniqueness + strip (devices) | Аналогично refs; `exclude_id`; no-op PUT меняет `updated_at` (Q13) |
| 14 | `standard`/`empty_standard` vs `refs_set` | `standard` зависит от `refs_set`, id совпадают; различие — по `overrides` (Q14) |

**Невоспроизводимо в Black-box** (зафиксировано, тесты не пишутся): race-ветки 409 (`reference_error`, `duplicate_id`, `integrity_error`), гонка при UNIQUE.

---

## 3. Лог покрытия

| Блок | Refs | Devices |
|---|---|---|
| metadata | 1 | — |
| CRUD happy path + аудит | 7 | 6 |
| пагинация / `total` | 2 | 3 |
| 404 / overflow / нецелый id | 2 | 2 |
| unknown fields / PUT unknown / audit | 4 | 4 |
| missing / null / type | 3 | 7 |
| FK (not found / type / ref kebab-case / порядок) | 3 | 5 |
| CHECK (`value_error` / `range_error`) | 1 | 4 |
| DELETE `in_use` | 1 | — |
| UNIQUE 409 (`unique`+`values`, partial PUT, own, strip) | 5 | 4 |
| strip-нормализация | 3 | 3 |
| body not JSON (5 вариантов) | 1 | 1 |
| наследование / override / reset / смена стандарта / level3 | — | 6 |
| `Decimal` в JSON | — | 1 |
| характеризационные (§8.2 / §9.2) | 7 | 8 |

**Все 400/409** проходят через `assert_4xx`, который рекурсивно проверяет отсутствие ключа `constraint` (П.2). **404** — через `assert_404_json` (JSON, `error`, без `details`, `application/json`).

---

## 4. Результат прогона

**Выполнен арбитром 15.11.2026.**

| Показатель | Значение |
|---|---|
| Команда | `pytest tests/independent -q` |
| Окружение | `.venv`, Windows, PowerShell |
| Собрано | 137 |
| Прошло | 137 |
| Провалено | 0 |
| Ошибок | 0 |
| Пропущено | 0 |
| Время | 35.04 s |
| Итог | 137 passed in 35.04s |

Фактический лог:

    .........................................................................................................................................               [100%]
    137 passed in 35.04s

**Интерпретация:** все строгие и характеризационные тесты прошли. Это означает:
- П.2: ни в одном ответе 400/409 нет ключа `constraint`; вместо него — `details.code` + `details.message` (`range_error`, `value_error`, `in_use`);
- П.3: `ref == "project-standard"` для `project_standard_id`; остальные FK — kebab-case;
- П.1: strip-нормализация работает, `"   "` → 400;
- П.4: race-ветка не воспроизводилась (зафиксировано как невоспроизводимое);
- UNIQUE 409: формат `unique` + `values` соответствует контракту, включая частичный PUT и strip;
- наследование/override/reset/смена стандарта — соответствуют контракту;
- характеризационные тесты (порядок `items`, `"system"`, no-op PUT, `created_at == updated_at`, `Decimal` как число) — совпали с зафиксированными решениями.

---

## 5. Расхождения с контрактом (находки)

**Находок нет.** Все 137 тестов прошли. Расхождений между контрактом (с учётом закрытых в диалоге пробелов Q1–Q14) и реализацией не обнаружено.

| № | Пункт контракта | Ожидаемо | Фактически | Тест |
|---|---|---|---|---|
| — | — | — | — | — |

**Примечание:** race-ветки 409 (`reference_error`, `duplicate_id`, `integrity_error`) в Black-box невоспроизводимы; их соответствие контракту остаётся непроверенным в этой итерации и требует отдельного подхода (например, интеграционного теста с параллельными транзакциями).

---

## 6. Оценка

Реализация на коммите 2c1d959 соответствует контракту CORE-TASK-005 по проверенным в Black-box аспектам; все 137 тестов прошли, расхождений не выявлено, кроме невоспроизводимых race-веток 409.