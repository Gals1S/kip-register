"""Generic CRUD для справочников Register.

Работает по реестру (registry.REFS): одна реализация на 20 таблиц.
Доменный слой — не знает про Flask; бросает исключения из exceptions.py.

Аудит (CORE-ADR-013): created_by/updated_by заполняются параметром
user (по умолчанию "system"; точка замены при появлении аутентификации).
created_at/updated_at — server_default и onupdate на уровне модели.

Уникальность — два слоя: предварительный SELECT (дружелюбное сообщение,
с подстановкой текущих значений при частичном обновлении) и
IntegrityError как страховка от гонок между пользователями.

Ошибки БД (CORE-TASK-005): системные имена ограничений не попадают
в API — db.errors переводит их в code/message. Race-ветка 409 (uq_*)
возвращает unique + values, как штатная проверка.
"""

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import UniqueConstraint, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from kip_register.db.errors import constraint_name, details_for_constraint
from kip_register.refs.exceptions import (
    RefDuplicateError,
    RefError,
    RefFKError,
    RefInUseError,
    RefNotFound,
    RefUnknown,
    RefValidationError,
)
from kip_register.refs.registry import REFS_BY_URL, FieldSpec, RefSpec

DEFAULT_USER = "system"
MAX_LIMIT = 10000

# Максимальное значение PostgreSQL INTEGER — id вне диапазона заведомо
# не существует; guard до session.get, иначе драйвер падает с
# "integer out of range" (500 вместо 404).
MAX_INTEGER_ID = 2_147_483_647

@dataclass
class ListResult:
    """Результат списка: записи и общее число."""

    items: list
    total: int

def get_spec(url: str) -> RefSpec:
    """Возвращает описание справочника по URL-имени."""
    spec = REFS_BY_URL.get(url)
    if spec is None:
        raise RefUnknown(f"Неизвестный справочник: {url}")
    return spec

def to_dict(obj) -> dict:
    """Сериализует запись в словарь по колонкам таблицы."""
    return {col.name: getattr(obj, col.name) for col in obj.__table__.columns}

# ---------------------------------------------------------------------------
# Чтение
# ---------------------------------------------------------------------------

def list_items(
    session: Session, url: str, limit: int | None = None, offset: int = 0
) -> ListResult:
    """Список записей справочника с пагинацией."""
    spec = get_spec(url)
    if limit is not None and (limit < 0 or limit > MAX_LIMIT):
        raise RefValidationError(
            f"limit должен быть в диапазоне 0..{MAX_LIMIT}",
            {"field": "limit"},
        )
    if offset < 0:
        raise RefValidationError(
            "offset не может быть отрицательным", {"field": "offset"}
        )

    model = spec.model
    total = session.scalar(select(func.count()).select_from(model))
    stmt = select(model).order_by(model.id)
    if offset:
        stmt = stmt.offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    items = list(session.scalars(stmt).all())
    return ListResult(items=items, total=total or 0)

def get_item(session: Session, url: str, item_id: int) -> object:
    """Одна запись по id.

    id вне диапазона PostgreSQL INTEGER — заведомо несуществующая
    запись (404). Guard до session.get: иначе драйвер падает с
    "integer out of range" (500), см. REG-REPORT-001, Q15.
    """
    spec = get_spec(url)
    if item_id < 1 or item_id > MAX_INTEGER_ID:
        raise RefNotFound(f"Запись {url}#{item_id} не найдена")
    obj = session.get(spec.model, item_id)
    if obj is None:
        raise RefNotFound(f"Запись {url}#{item_id} не найдена")
    return obj

# ---------------------------------------------------------------------------
# Валидация
# ---------------------------------------------------------------------------

def _validate_payload(
    session: Session, spec: RefSpec, data: dict, *, partial: bool
) -> dict:
    """Проверяет входные данные и возвращает очищенный словарь полей.

    partial=False — создание (все обязательные поля нужны).
    partial=True — обновление (переданы только изменяемые поля).
    """
    if not isinstance(data, dict):
        raise RefValidationError("Тело запроса должно быть JSON-объектом")

    known = {f.name for f in spec.fields}
    unknown = sorted(set(data) - known)
    if unknown:
        raise RefValidationError(
            f"Неизвестные поля: {', '.join(unknown)}",
            {"fields": unknown},
        )

    cleaned: dict = {}
    for field_spec in spec.fields:
        present = field_spec.name in data
        if not present:
            if field_spec.required and not partial:
                raise RefValidationError(
                    f"Отсутствует обязательное поле: {field_spec.name}",
                    {"field": field_spec.name},
                )
            continue

        value = data[field_spec.name]
        if value is None:
            if field_spec.required:
                raise RefValidationError(
                    f"Поле {field_spec.name} не может быть пустым",
                    {"field": field_spec.name},
                )
            cleaned[field_spec.name] = None
            continue

        cleaned[field_spec.name] = _validate_value(
            session, spec, field_spec, value
        )

    return cleaned

def _validate_value(
    session: Session, spec: RefSpec, field_spec: FieldSpec, value
) -> object:
    """Проверяет значение одного поля по типу."""
    if field_spec.kind == "str":
        if not isinstance(value, str):
            raise RefValidationError(
                f"Поле {field_spec.name} должно быть строкой",
                {"field": field_spec.name},
            )
        text = value.strip()
        if not text:
            raise RefValidationError(
                f"Поле {field_spec.name} не может быть пустым",
                {"field": field_spec.name},
            )
        if field_spec.max_length is not None and len(text) > field_spec.max_length:
            raise RefValidationError(
                f"Поле {field_spec.name} длиннее {field_spec.max_length} символов",
                {"field": field_spec.name},
            )
        return text

    if field_spec.kind == "int":
        # bool — подкласс int, но недопустим как число.
        if isinstance(value, bool) or not isinstance(value, int):
            raise RefValidationError(
                f"Поле {field_spec.name} должно быть целым числом",
                {"field": field_spec.name},
            )
        return value

    if field_spec.kind == "float":
        # bool недопустим как число.
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise RefValidationError(
                f"Поле {field_spec.name} должно быть числом",
                {"field": field_spec.name},
            )
        return float(value)

    if field_spec.kind == "bool":
        if not isinstance(value, bool):
            raise RefValidationError(
                f"Поле {field_spec.name} должно быть логическим значением (true/false)",
                {"field": field_spec.name},
            )
        return value

    if field_spec.kind == "fk":
        if isinstance(value, bool) or not isinstance(value, int):
            raise RefValidationError(
                f"Поле {field_spec.name} должно быть целым числом (id)",
                {"field": field_spec.name},
            )
        target_spec = get_spec(field_spec.ref)  # type: ignore[arg-type]
        exists = session.get(target_spec.model, value)
        if exists is None:
            raise RefFKError(
                f"Поле {field_spec.name}: запись {field_spec.ref}#{value} не найдена",
                {"field": field_spec.name, "ref": field_spec.ref, "id": value},
            )
        return value

    raise RefError(f"Неизвестный тип поля: {field_spec.kind}")

def _check_unique(
    session: Session,
    spec: RefSpec,
    cleaned: dict,
    *,
    current=None,
) -> None:
    """Предварительная проверка уникальности.

    Для каждой unique-группы собирает значения: переданные в cleaned,
    недостающие — из текущей записи (current, при обновлении). Так
    частичный PUT с неполной группой ловит конфликт до flush и
    возвращает полный details (unique + values), как требует 3.1.

    При создании (current=None) все поля группы обязательны и уже
    проверены валидацией — неполных групп нет.
    """
    model = spec.model
    for group in spec.unique:
        values: dict = {}
        complete = True
        for col in group:
            if col in cleaned:
                values[col] = cleaned[col]
            elif current is not None:
                values[col] = getattr(current, col)
            else:
                complete = False
                break
        if not complete:
            continue

        stmt = select(model.id).where(
            *(getattr(model, col) == values[col] for col in group)
        )
        if current is not None:
            stmt = stmt.where(model.id != current.id)
        if session.scalar(stmt.limit(1)) is not None:
            raise RefDuplicateError(
                f"Запись с такими значениями уже существует: "
                f"{', '.join(f'{c}={values[c]!r}' for c in group)}",
                {"unique": list(group), "values": values},
            )

# ---------------------------------------------------------------------------
# Race-ветка 409: разбор IntegrityError по uq_
# ---------------------------------------------------------------------------

def _unique_fields_for(model, name: str) -> tuple[str, ...] | None:
    """Поля UNIQUE-группы по имени ограничения в модели.

    Нужно для race-ветки 409: IntegrityError несёт имя ограничения,
    но не поля; извлекаем их из __table__.constraints. None —
    ограничение не найдено (не uq_ или имя не совпало).
    """
    for constraint in model.__table__.constraints:
        if isinstance(constraint, UniqueConstraint) and constraint.name == name:
            return tuple(col.name for col in constraint.columns)
    return None

def _race_duplicate(
    exc: IntegrityError, model, *, values: dict
) -> RefDuplicateError | None:
    """Формирует RefDuplicateError для race-ветки 409 (uq_*).

    values — снимок значений полей (переданных + текущих) до flush.
    Если ограничение не uq_ или не найдено в модели — None.
    """
    name = constraint_name(exc)
    if not name.startswith("uq_"):
        return None
    fields = _unique_fields_for(model, name)
    if not fields:
        return None
    group_values = {f: values.get(f) for f in fields}
    return RefDuplicateError(
        f"Запись с такими значениями уже существует: "
        f"{', '.join(f'{c}={group_values[c]!r}' for c in fields)}",
        {"unique": list(fields), "values": group_values},
    )

# ---------------------------------------------------------------------------
# Запись
# ---------------------------------------------------------------------------

def create_item(
    session: Session, url: str, data: dict, user: str = DEFAULT_USER
) -> object:
    """Создаёт запись справочника."""
    spec = get_spec(url)
    cleaned = _validate_payload(session, spec, data, partial=False)
    _check_unique(session, spec, cleaned, current=None)

    obj = spec.model(**cleaned)
    obj.created_by = user
    obj.updated_by = user
    session.add(obj)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        race = _race_duplicate(exc, spec.model, values=cleaned)
        if race is not None:
            raise race from exc
        raise RefValidationError(
            details_for_constraint(
                constraint_name(exc), operation="insert"
            )["message"],
            details_for_constraint(constraint_name(exc), operation="insert"),
        ) from exc
    session.commit()
    session.refresh(obj)
    return obj

def update_item(
    session: Session, url: str, item_id: int, data: dict, user: str = DEFAULT_USER
) -> object:
    """Частичное обновление записи справочника.

    updated_at выставляется явно: SQLAlchemy не эмитит UPDATE, если
    значения не изменились (no-op), и onupdate не срабатывает.
    Контракт 2.5 требует «updated_at меняется» — выставляем явно,
    чтобы UPDATE эмитился всегда (REG-REPORT-001, Q4).
    """
    spec = get_spec(url)
    obj = get_item(session, url, item_id)
    cleaned = _validate_payload(session, spec, data, partial=True)
    if not cleaned:
        raise RefValidationError("Нет полей для обновления")
    _check_unique(session, spec, cleaned, current=obj)

    # Снимок значений для race-ветки: переданные + текущие.
    snapshot = {
        f.name: cleaned.get(f.name, getattr(obj, f.name)) for f in spec.fields
    }

    for name, value in cleaned.items():
        setattr(obj, name, value)
    obj.updated_by = user
    obj.updated_at = datetime.now(timezone.utc)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        race = _race_duplicate(exc, spec.model, values=snapshot)
        if race is not None:
            raise race from exc
        raise RefValidationError(
            details_for_constraint(
                constraint_name(exc), operation="update"
            )["message"],
            details_for_constraint(constraint_name(exc), operation="update"),
        ) from exc
    session.commit()
    session.refresh(obj)
    return obj

def delete_item(session: Session, url: str, item_id: int) -> None:
    """Удаляет запись справочника."""
    spec = get_spec(url)
    obj = get_item(session, url, item_id)
    session.delete(obj)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        details = details_for_constraint(
            constraint_name(exc), operation="delete"
        )
        if details["code"] == "in_use":
            raise RefInUseError(details["message"], details) from exc
        raise RefFKError(details["message"], details) from exc
    session.commit()