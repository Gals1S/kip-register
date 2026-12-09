# REG-CONTRACT: API помещений Register

**Проект:** KIP_Register  
**Дата:** 10.12.2026  
**Назначение:** карта контрактов для независимого Black-box тестирования API помещений.  
Документ описывает внешнее поведение API: эндпоинты, форматы, коды ошибок.  
Внутренняя реализация не описывается — тестировщик проверяет поведение через HTTP.

## 1. Общие сведения

- Базовый префикс: `/api/rooms`
- Формат: JSON, кодировка UTF-8
- Даты — ISO 8601 (RFC 3339), микросекунды, смещение `+00:00` (UTC)
- `id` — целое положительное (PostgreSQL INTEGER, 1..2 147 483 647)

## 2. Эндпоинты

| Метод | Путь | Назначение | Успех |
| --- | --- | --- | --- |
| GET | `/api/rooms` | список (?project_id=&limit=&offset=) | 200 |
| POST | `/api/rooms` | создание | 201 |
| GET | `/api/rooms/<id>` | одно помещение | 200 |
| PUT | `/api/rooms/<id>` | обновление (частичное) | 200 |
| DELETE | `/api/rooms/<id>` | удаление | 204 |

### 2.1. GET /api/rooms — список помещений

Query-параметры (необязательные):
- `project_id` — целое. Фильтрует список по проекту.
- `limit` — целое, 0..10000. Ограничивает число записей.
- `offset` — целое, ≥ 0. Пропускает первые N записей.

Дефолты: нет `limit` — все записи; нет `offset` — 0; нет `project_id` — все проекты.

Ответ 200:
```json
{
   "items": [
     {
       "id": 1,
       "project_id": 5,
       "number": "101",
       "name": "Насосная",
       "deck": "Главная палуба",
       "construction_area": "Район А",
       "required_ip_rating_id": 7,
       "required_ex_marking_id": 2,
       "required_climate_rating_id": 1,
       "created_by": "system",
       "created_at": "2026-12-01T18:00:00.123456+00:00",
       "updated_by": "system",
       "updated_at": "2026-12-01T18:00:00.123456+00:00"
     }
   ],
   "total": 1
}
```

Пустая таблица: `items == []`, `total == 0`, код 200.  
Неизвестные query-параметры игнорируются.

## 3. Создание (POST)

Тело: JSON-объект. Обязательные: `project_id`, `number`, `name`. Остальные — необязательные.  
Ответ 201: полный объект помещения.

## 4. Обновление (PUT)

Частичное: переданы только изменяемые поля. Пустой `{}` → 400.  
`number` или `name`: `null` → 400.  
`project_id`, `deck` или `construction_area`: попытка изменить значение после создания → 400, `details.field` (контроль на уровне приложения, §6.1 `REG-ARCH-db.md`).

Ответ 200: полный объект помещения. `updated_at` меняется, в том числе при PUT с идентичными значениями (no-op).

## 5. Формат ошибок

| Код | Условие | details |
| --- | --- | --- |
| 400 | Тело запроса не JSON-объект | — |
| 400 | Неизвестное поле | `fields`: полный отсортированный список |
| 400 | Отсутствует обязательное поле (`project_id`, `number`, `name`) | `field` |
| 400 | `null` в обязательном поле | `field` |
| 400 | Строка: не строка / пустая (после strip) / длиннее max_length | `field` |
| 400 | Попытка изменить `project_id`, `deck` или `construction_area` через PUT | `field` |
| 400 | PUT без полей | — |
| 400 | FK: запись не найдена | `field`, `ref`, `id` |
| 404 | Помещение не найдено (включая `id` вне диапазона INTEGER) | — |
| 409 | Дубликат `(project_id, number)` | `unique: ["project_id", "number"]`, `values: {"project_id": ..., "number": ...}` |
| 409 | Удаление помещения, на которое ссылаются узлы (device, cabinet, junction_box) | `details` содержит `code: "in_use"` и `message` |

## 6. Поля помещения

| Поле | Тип | Обязательное | max_length |
| --- | --- | --- | --- |
| `project_id` | FK project | да | — |
| `number` | str | да | 20 |
| `name` | str | да | 100 |
| `deck` | str | нет | 50 |
| `construction_area` | str | нет | 50 |
| `required_ip_rating_id` | FK ip-rating | нет | — |
| `required_ex_marking_id` | FK ex-marking | нет | — |
| `required_climate_rating_id` | FK climate-rating | нет | — |
| `created_by`, `created_at`, `updated_by`, `updated_at` | аудит | — | — |

## 7. Правила валидации

- Строки: тип `str`, после `strip()` не пустая, длина ≤ `max_length`. Все строковые значения очищаются от пробелов по краям до валидации и записи.
- Целые: `int`, не `bool`.
- FK: `int`, не `bool`, запись существует.
- NULL: nullable — допустим; обязательное — 400, `details.field`.
- Аудит: `created_by`/`updated_by` — строка, не `null` (значение `"system"`); `created_at` = `updated_at` при создании; ISO 8601 UTC.
- Уникальность `(project_id, number)` — в рамках проекта. Два помещения с одинаковым `number` в разных проектах → 201. В одном проекте → 409.
- Нормализация `number` в UNIQUE 409: `strip` до проверки; `values.number` — нормализованное.
- Удаление `room`: если на помещение ссылаются узлы (приборы, шкафы, коробки), БД блокирует удаление (FK NO ACTION). API возвращает 409 `in_use`.