"""Сервис CRUD для приборов Register.

Прибор ссылается на проектный стандарт (project_standard). Наследуемые
поля: NULL в device = «взять из стандарта», значение = переопределение.
GET возвращает эффективные значения (override или из стандарта) в
основных полях + список overrides (какие поля переопределены).

PUT: отсутствует = не трогать; значение = override; null = сброс
override (наследуемые) или пусто (уровень 3). Обязательные (tag,
project_standard_id) null не принимают.

История переопределений (device_override_history) — отдельная задача;
здесь «отслеживаемо» выполняется частично через updated_by/updated_at.

Ошибки БД (CORE-TASK-005): системные имена ограничений не попадают
в API — db.errors переводит их в code/message. Race-ветка 409 (tag)
возвращает unique + values, как штатная проверка. ref для
project_standard_id — kebab-case ("project-standard"), как у справочников.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import UniqueConstraint, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from kip_register.db.device import Device
from kip_register.db.errors import constraint_name, details_for_constraint
from kip_register.db.standard import ProjectStandard
from kip_register.refs.exceptions import (
    RefDuplicateError,
    RefError,
    RefFKError,
    RefInUseError,
    RefNotFound,
    RefValidationError,
)
from kip_register.refs.registry import REFS_BY_URL

DEFAULT_USER = "system"
MAX_LIMIT = 10000
MAX_INTEGER_ID = 2_147_483_647


@dataclass(frozen=True)
class FieldSpec:
    """Описание поля прибора."""

    name: str
    kind: str  # "str" | "int" | "numeric" | "fk"
    required: bool = False
    max_length: int | None = None
    ref: str | None = None
    fk_model: type | None = None
    inherited: bool = False


DEVICE_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec("tag", "str", required=True, max_length=100),
    FieldSpec(
        "project_standard_id",
        "fk",
        required=True,
        fk_model=ProjectStandard,
        ref="project-standard",
    ),
    # Наследуемые (9)
    FieldSpec("ip_rating_id", "fk", ref="ip-rating", inherited=True),
    FieldSpec("ex_marking_id", "fk", ref="ex-marking", inherited=True),
    FieldSpec("climate_rating_id", "fk", ref="climate-rating", inherited=True),
    FieldSpec("wetted_material_id", "fk", ref="wetted-material", inherited=True),
    FieldSpec("body_material_id", "fk", ref="body-material", inherited=True),
    FieldSpec(
        "process_connection_type_id",
        "fk",
        ref="process-connection-type",
        inherited=True,
    ),
    FieldSpec("process_connection_size", "str", max_length=100, inherited=True),
    FieldSpec(
        "cable_entry_type_id", "fk", ref="cable-entry-type", inherited=True
    ),
    FieldSpec("cable_entry_count", "int", inherited=True),
    # Уровень 3
    FieldSpec("range_min", "numeric"),
    FieldSpec("range_max", "numeric"),
    FieldSpec("range_unit_id", "fk", ref="unit"),
    FieldSpec("process_medium", "str", max_length=200),
    FieldSpec("design_pressure", "numeric"),
    FieldSpec("design_temperature", "numeric"),
    FieldSpec("operating_pressure", "numeric"),
    FieldSpec("operating_temperature", "numeric"),
    FieldSpec("process_range", "str", max_length=200),
    FieldSpec("purchase_status_id", "fk", ref="purchase-status"),
    FieldSpec("purchase_basis", "str", max_length=500),
    FieldSpec("room_id", "fk", ref="room"),
    FieldSpec("mounting_type_id", "fk", ref="mounting-type"),
    FieldSpec("mounting_drawing_ref", "str", max_length=500),
)

FIELDS_BY_NAME: dict[str, FieldSpec] = {f.name: f for f in DEVICE_FIELDS}
INHERITED_FIELDS: tuple[str, ...] = tuple(
    f.name for f in DEVICE_FIELDS if f.inherited
)


# ---------------------------------------------------------------------------
# Сериализация
# ---------------------------------------------------------------------------


def device_to_dict(device: Device, standard: ProjectStandard | None) -> dict:
    """Сериализует прибор: эффективные значения + overrides.

    В основных полях — эффективное значение: override из device, если
    задан, иначе значение из стандарта. overrides — список наследуемых
    полей, переопределённых в device.
    """
    result = {col.name: getattr(device, col.name) for col in device.__table__.columns}

    overrides: list[str] = []
    for name in INHERITED_FIELDS:
        raw = getattr(device, name)
        if raw is not None:
            overrides.append(name)
        elif standard is not None:
            result[name] = getattr(standard, name)

    result["overrides"] = overrides
    return result


def _load_standard(session: Session, standard_id: int) -> ProjectStandard:
    """Загружает проектный стандарт или 404."""
    standard = session.get(ProjectStandard, standard_id)
    if standard is None:
        raise RefNotFound(f"Проектный стандарт #{standard_id} не найден")
    return standard


# ---------------------------------------------------------------------------
# Чтение
# ---------------------------------------------------------------------------


def list_items(
    session: Session, limit: int | None = None, offset: int = 0
) -> tuple[list[dict], int]:
    """Список приборов с пагинацией; эффективные значения."""
    if limit is not None and (limit < 0 or limit > MAX_LIMIT):
        raise RefValidationError(
            f"limit должен быть в диапазоне 0..{MAX_LIMIT}",
            {"field": "limit"},
        )
    if offset < 0:
        raise RefValidationError(
            "offset не может быть отрицательным", {"field": "offset"}
        )

    total = session.scalar(select(func.count()).select_from(Device)) or 0
    stmt = select(Device).order_by(Device.id)
    if offset:
        stmt = stmt.offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    devices = list(session.scalars(stmt).all())

    standards: dict[int, ProjectStandard] = {}
    for d in devices:
        if d.project_standard_id not in standards:
            standards[d.project_standard_id] = _load_standard(
                session, d.project_standard_id
            )

    return [device_to_dict(d, standards[d.project_standard_id]) for d in devices], total


def get_item(session: Session, item_id: int) -> dict:
    """Один прибор по id; эффективные значения."""
    device = _get_device(session, item_id)
    standard = _load_standard(session, device.project_standard_id)
    return device_to_dict(device, standard)


def _get_device(session: Session, item_id: int) -> Device:
    """Загружает модель прибора или 404 (с guard диапазона INTEGER)."""
    if item_id < 1 or item_id > MAX_INTEGER_ID:
        raise RefNotFound(f"Прибор #{item_id} не найден")
    device = session.get(Device, item_id)
    if device is None:
        raise RefNotFound(f"Прибор #{item_id} не найден")
    return device


# ---------------------------------------------------------------------------
# Валидация
# ---------------------------------------------------------------------------


def _validate_payload(session: Session, data: dict, *, partial: bool) -> dict:
    """Проверяет входные данные, возвращает очищенный словарь полей."""
    if not isinstance(data, dict):
        raise RefValidationError("Тело запроса должно быть JSON-объектом")

    known = set(FIELDS_BY_NAME)
    unknown = sorted(set(data) - known)
    if unknown:
        raise RefValidationError(
            f"Неизвестные поля: {', '.join(unknown)}",
            {"fields": unknown},
        )

    cleaned: dict = {}
    for field_spec in DEVICE_FIELDS:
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

        cleaned[field_spec.name] = _validate_value(session, field_spec, value)

    return cleaned


def _validate_value(session: Session, field_spec: FieldSpec, value) -> object:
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
        if isinstance(value, bool) or not isinstance(value, int):
            raise RefValidationError(
                f"Поле {field_spec.name} должно быть целым числом",
                {"field": field_spec.name},
            )
        return value

    if field_spec.kind == "numeric":
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise RefValidationError(
                f"Поле {field_spec.name} должно быть числом",
                {"field": field_spec.name},
            )
        return Decimal(str(value))

    if field_spec.kind == "fk":
        if isinstance(value, bool) or not isinstance(value, int):
            raise RefValidationError(
                f"Поле {field_spec.name} должно быть целым числом (id)",
                {"field": field_spec.name},
            )
        target_model = _fk_target_model(field_spec)
        exists = session.get(target_model, value)
        if exists is None:
            raise RefFKError(
                f"Поле {field_spec.name}: запись {field_spec.ref}#{value} не найдена",
                {"field": field_spec.name, "ref": field_spec.ref, "id": value},
            )
        return value

    raise RefError(f"Неизвестный тип поля: {field_spec.kind}")


def _fk_target_model(field_spec: FieldSpec) -> type:
    """Модель-цель для FK: явная или из справочника."""
    if field_spec.fk_model is not None:
        return field_spec.fk_model
    if field_spec.ref is None:
        raise RefError(f"Поле {field_spec.name}: не задана цель FK")
    return REFS_BY_URL[field_spec.ref].model


def _check_tag_unique(
    session: Session, tag: str, exclude_id: int | None
) -> None:
    """Предварительная проверка уникальности tag."""
    stmt = select(Device.id).where(Device.tag == tag)
    if exclude_id is not None:
        stmt = stmt.where(Device.id != exclude_id)
    if session.scalar(stmt.limit(1)) is not None:
        raise RefDuplicateError(
            f"Прибор с tag={tag!r} уже существует",
            {"unique": ["tag"], "values": {"tag": tag}},
        )


# ---------------------------------------------------------------------------
# Race-ветка 409: разбор IntegrityError по uq_
# ---------------------------------------------------------------------------


def _unique_fields_for(model, name: str) -> tuple[str, ...] | None:
    """Поля UNIQUE-группы по имени ограничения в модели."""
    for constraint in model.__table__.constraints:
        if isinstance(constraint, UniqueConstraint) and constraint.name == name:
            return tuple(col.name for col in constraint.columns)
    return None


def _race_duplicate(
    exc: IntegrityError, model, *, values: dict
) -> RefDuplicateError | None:
    """Формирует RefDuplicateError для race-ветки 409 (uq_*)."""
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


def _integrity_exception(exc: IntegrityError, *, operation: str) -> RefError:
    """Доменное исключение для не-uq_ IntegrityError по code."""
    name = constraint_name(exc)
    details = details_for_constraint(name, operation=operation)
    code = details["code"]
    if code == "in_use":
        return RefInUseError(details["message"], details)
    if code == "reference_error":
        return RefFKError(details["message"], details)
    if code == "duplicate_id":
        return RefDuplicateError(details["message"], details)
    return RefValidationError(details["message"], details)


# ---------------------------------------------------------------------------
# Запись
# ---------------------------------------------------------------------------


def create_item(
    session: Session, data: dict, user: str = DEFAULT_USER
) -> dict:
    """Создаёт прибор."""
    cleaned = _validate_payload(session, data, partial=False)
    _check_tag_unique(session, cleaned["tag"], exclude_id=None)

    now = datetime.now(timezone.utc)
    device = Device(**cleaned)
    device.created_by = user
    device.created_at = now
    device.updated_by = user
    device.updated_at = now
    session.add(device)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        race = _race_duplicate(exc, Device, values=cleaned)
        if race is not None:
            raise race from exc
        raise _integrity_exception(exc, operation="insert") from exc
    session.commit()
    session.refresh(device)

    standard = _load_standard(session, device.project_standard_id)
    return device_to_dict(device, standard)


def update_item(
    session: Session, item_id: int, data: dict, user: str = DEFAULT_USER
) -> dict:
    """Частичное обновление прибора.

    Для наследуемых полей: значение = override, null = сброс override.
    Для полей уровня 3: null = пусто. updated_at выставляется явно,
    чтобы UPDATE эмитился и при no-op (REG-REPORT-001, Q4).
    """
    device = _get_device(session, item_id)
    cleaned = _validate_payload(session, data, partial=True)
    if not cleaned:
        raise RefValidationError("Нет полей для обновления")
    if "tag" in cleaned:
        _check_tag_unique(session, cleaned["tag"], exclude_id=device.id)

    # Снимок для race-ветки: переданные + текущие.
    snapshot = {
        f.name: cleaned.get(f.name, getattr(device, f.name)) for f in DEVICE_FIELDS
    }

    for name, value in cleaned.items():
        setattr(device, name, value)
    device.updated_by = user
    device.updated_at = datetime.now(timezone.utc)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        race = _race_duplicate(exc, Device, values=snapshot)
        if race is not None:
            raise race from exc
        raise _integrity_exception(exc, operation="update") from exc
    session.commit()
    session.refresh(device)

    standard = _load_standard(session, device.project_standard_id)
    return device_to_dict(device, standard)


def delete_item(session: Session, item_id: int) -> None:
    """Удаляет прибор."""
    device = _get_device(session, item_id)
    session.delete(device)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise _integrity_exception(exc, operation="delete") from exc
    session.commit()