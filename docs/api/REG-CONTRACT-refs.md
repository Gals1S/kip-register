# REG-CONTRACT: API справочников Register

**Проект:** KIP_Register
**Версия контракта Core:** KIP_Core v1.1
**Дата:** 13.11.2026
**Задание:** `CORE-TASK-003-refs-crud.md`
**Назначение:** карта контрактов для независимого Black-box тестирования API справочников.

> Документ описывает **внешнее поведение** API: эндпоинты, форматы, коды ошибок.
> Внутренняя реализация (структура кода, имена функций сервиса) не описывается —
> тестировщик проверяет поведение через HTTP.

---

## 1. Общие сведения

- Базовый префикс: `/api/refs`
- Формат: JSON (`Content-Type: application/json`)
- Кодировка: UTF-8
- `id` — целое положительное число, присваивается сервером
- `<ref>` — URL-имя справочника (см. раздел 5), kebab-case, без префикса `ref_`

## 2. Эндпоинты

### 2.1. GET /api/refs — список справочников

Возвращает метаданные всех 18 справочников.

**Ответ 200:**
```json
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
```

### 2.2. GET /api/refs/&lt;ref&gt; — список записей

**Query-параметры (необязательные):**
- `limit` — целое, 0..10000. Ограничивает число записей.
- `offset` — целое, ≥ 0. Пропускает первые N записей.

**Ответ 200:**
```json
{
  "items": [{"id": 1, "name": "...", "created_by": "system", ...}],
  "total": 1
}
```

`total` — общее число записей (без учёта limit/offset).

**Ошибки:**
- `limit` не целое → 400
- `limit` < 0 или > 10000 → 400
- `offset` не целое → 400
- `offset` < 0 → 400

### 2.3. POST /api/refs/&lt;ref&gt; — создание

**Тело запроса:** JSON-объект с полями справочника (см. раздел 5).

**Ответ 201:** созданная запись целиком, включая `id`, `created_by`, `created_at`, `updated_by`, `updated_at`.

**Поля аудита** (`created_by`, `created_at`, `updated_by`, `updated_at`) заполняются сервером; передавать их в теле запроса запрещено (→ 400 «Неизвестные поля»).

### 2.4. GET /api/refs/&lt;ref&gt;/&lt;id&gt; — одна запись

**Ответ 200:** запись целиком.
**Ответ 404:** запись не найдена.

### 2.5. PUT /api/refs/&lt;ref&gt;/&lt;id&gt; — обновление

**Тело запроса:** JSON-объект; допускается частичное обновление (только изменяемые поля). Пустой объект `{}` → 400.

**Ответ 200:** обновлённая запись целиком. `updated_at` меняется, `created_at`/`created_by` не меняются.

**Ошибки:** те же, что при создании (400/409), плюс 404.

### 2.6. DELETE /api/refs/&lt;ref&gt;/&lt;id&gt; — удаление

**Ответ 204:** пустое тело.
**Ответ 404:** запись не найдена.
**Ответ 409:** запись используется другими данными (FK).

## 3. Формат ошибок

Все ошибки — JSON вида:
```json
{"error": "текст ошибки", "details": {...}}
```
`details` — необязательное поле; его состав зависит от ошибки.

### 3.1. Таблица кодов

| Код | Условие | `details` (если есть) |
|---|---|---|
| 400 | Неизвестный справочник `<ref>` | — |
| 400 | Тело запроса не JSON-объект | — |
| 400 | Неизвестное поле в теле | `fields`: список имён |
| 400 | Отсутствует обязательное поле | `field`: имя |
| 400 | Поле строковое: не строка / пустая / длиннее max_length | `field`: имя |
| 400 | Поле целое: не int или bool | `field`: имя |
| 400 | Поле FK: не int или bool | `field`: имя |
| 400 | Поле FK: запись не найдена | `field`, `ref`, `id` |
| 400 | Нарушено CHECK-ограничение | `constraint`: имя |
| 400 | PUT без полей для обновления | — |
| 400 | `limit`/`offset` не целые, вне диапазона | `field` |
| 404 | Запись не найдена | — |
| 409 | Нарушено UNIQUE (создание/обновление) | `unique`: список полей, `values` |
| 409 | Удаление используемой записи | `constraint`: имя |

**Различие 400 и 409:**
- 400 — данные неверны сами по себе (тип, пусто, FK на несуществующее, CHECK).
- 409 — данные корректны, но конфликтуют с существующими (дубликат, ссылка из других таблиц).

**Порядок проверок при создании:**
1. Неизвестное поле → 400
2. Обязательное поле отсутствует → 400
3. Тип/длина/пустота → 400
4. FK существует → 400
5. UNIQUE → 409

## 4. Правила валидации

- **Строки:** тип `str`, после `strip()` не пустая, длина ≤ `max_length`.
- **Целые:** тип `int`, не `bool` (в Python `bool` — подкласс `int`, но отвергается).
- **FK:** тип `int`, не `bool`, запись с таким id существует в целевом справочнике.
- **NULL:** передача `null` в nullable-поле допустима (для `ref_room.deck`, `construction_area`); в обязательное поле — 400.
- **Аудит:** `created_by` = `updated_by` = `"system"` (заглушка до появления аутентификации).

## 5. Справочники

| URL | Поля (обязательные / необязательные) | UNIQUE | Особое |
|---|---|---|---|
| `device-type` | name (str, 200) | name | — |
| `manufacturer` | name (str, 200) | name | — |
| `device-model` | name (str, 200), device_type_id (FK device-type), manufacturer_id (FK manufacturer) | (name, manufacturer_id) | — |
| `electrical-implementation` | name (str, 200), core_count (int) | — | CHECK core_count > 0 |
| `setpoint-level` | code (str, 10) | code | — |
| `ip-rating` | code (str, 20) | code | — |
| `ex-marking` | code (str, 100) | code | — |
| `climate-rating` | code (str, 50) | code | — |
| `wetted-material` | name (str, 200) | name | — |
| `body-material` | name (str, 200) | name | — |
| `process-connection-type` | name (str, 200) | name | — |
| `cable-entry-type` | name (str, 200) | name | — |
| `unit` | name (str, 50) | name | — |
| `document` | doc_type (str, 100), number (str, 100), revision (str, 50), name (str, 500) | (doc_type, number, revision) | — |
| `purchase-status` | name (str, 100) | name | — |
| `control-system` | name (str, 100) | name | — |
| `room` | number (str, 100), name (str, 200), deck (str, 100, nullable), construction_area (str, 100, nullable) | number | — |
| `mounting-type` | name (str, 200) | name | — |

## 6. Примеры

### Успешное создание
```
POST /api/refs/device-type
{"name": "Датчик давления"}
→ 201
{"id": 1, "name": "Датчик давления", "created_by": "system", "created_at": "...", "updated_by": "system", "updated_at": "..."}
```

### Дубликат
```
POST /api/refs/device-type
{"name": "Датчик давления"}
→ 409
{"error": "...", "details": {"unique": ["name"], "values": {"name": "Датчик давления"}}}
```

### FK на несуществующую запись
```
POST /api/refs/device-model
{"name": "М", "device_type_id": 999, "manufacturer_id": 999}
→ 400
{"error": "...", "details": {"field": "device_type_id", "ref": "device-type", "id": 999}}
```

### CHECK
```
POST /api/refs/electrical-implementation
{"name": "X", "core_count": 0}
→ 400
{"error": "...", "details": {"constraint": "ck_ref_electrical_implementation_core_count_positive"}}
```

### Удаление используемой записи
```
DELETE /api/refs/device-type/1
→ 409
{"error": "...", "details": {"constraint": "fk_ref_device_model_device_type_id_ref_device_type"}}
```

## 7. Что не входит в контракт

- Аутентификация и авторизация (пока нет; `created_by` = `"system"`).
- Интерфейс пользователя (HTML/JS).
- Справочники вне списка 18.
- Внутренние функции сервисного слоя — тестировщик проверяет только HTTP.

## 8. Пробелы в спецификации (для тестировщика)

Честно перечисляю места, где контракт допускает неоднозначность — тестировщик должен зафиксировать их как «Пробел в спецификации», а не писать тест наугад:

1. **Порядок записей в списке.** Контракт не обещает сортировку. Тест на порядок писать не следует.
2. **`total` при limit=0.** Не описано: `total` = общее число или 0? Рекомендация: общее число (total считается отдельно от limit).
3. **UPDATE с `null` в nullable-поле.** Контракт говорит «NULL допустим», но не описывает, как отличить «поле не передано» от «передано null». Рекомендация: переданное `null` — записывается как NULL; непереданное — не меняется.
4. **Регистр при проверке unique.** Контракт не описывает регистрозависимость: `"Датчик"` и `"датчик"` — дубликат или нет? Рекомендация: PostgreSQL UNIQUE по умолчанию регистрозависим.
5. **Кириллица в `max_length`.** Длина считается в символах или байтах? Рекомендация: в символах (`len(str)`).