"""Сервис CRUD для приборов Register.

Прибор может быть создан без модели (черновик, CORE-ADR-014): 
ref_device_model_id = NULL, сигналы не создаются.
При назначении/смене модели сигналы синхронизируются по позиции (§7.3 REG-ARCH-db.md):
- совпадающие позиции сохраняются (id и история не затрагиваются);
- отсутствующие в новом шаблоне удаляются (инженер подтверждает);
- новые позиции создаются со значениями по умолчанию из шаблона.

Наследуемые поля: NULL в device = «взять из модели», значение = переопределение.
GET возвращает эффективные значения + overrides.

PUT: отсутствует = не трогать; значение = override; null = сброс override.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import UniqueConstraint, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from kip_register.db.device import Device
from kip_register.db.errors import constraint_name, details_for_constraint
from kip_register.db.model_signal import RefDeviceModelSignal
from kip_register.db.signal import Signal
from kip_register.db.refs import RefDeviceModel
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
    FieldSpec("tag", "str", required=True, max_length=50),
    # ref_device_model_id nullable (CORE-ADR-014): прибор-черновик.
    FieldSpec(
        "ref_device_model_id",
        "fk",
        required=False,
        fk_model=RefDeviceModel,
        ref="device-model",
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
    FieldSpec("process_connection_size", "str", max_length=20, inherited=True),
    FieldSpec(
        "cable_entry_type_id", "fk", ref="cable-entry-type", inherited=True
    ),
    FieldSpec("cable_entry_count", "int", inherited=True),
    # Уровень 3 (не наследуются)
    FieldSpec("range_min", "numeric"),
    FieldSpec("range_max", "numeric"),
    FieldSpec("range_unit_id", "fk", ref="unit"),
    FieldSpec("process_medium", "str", max_length=50),
    FieldSpec("design_pressure", "numeric"),
    FieldSpec("design_pressure_unit_id", "fk", ref="unit"),
    FieldSpec("design_temperature", "numeric"),
    FieldSpec("design_temperature_unit_id", "fk", ref="unit"),
    FieldSpec("operating_pressure", "numeric"),
    FieldSpec("operating_pressure_unit_id", "fk", ref="unit"),
    FieldSpec("operating_temperature", "numeric"),
    FieldSpec("operating_temperature_unit_id", "fk", ref="unit"),
    FieldSpec("process_range_min", "numeric"),
    FieldSpec("process_range_max", "numeric"),
    FieldSpec("process_range_unit_id", "fk", ref="unit"),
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

def device_to_dict(device: Device, model: RefDeviceModel | None) -> dict:
    """Сериализует прибор: эффективные значения + overrides."""
    result = {col.name: getattr(device, col.name) for col in device.__table__.columns}

    overrides: list[str] = []
    for name in INHERITED_FIELDS:
        raw = getattr(device, name)
        if raw is not None:
            overrides.append(name)
        elif model is not None:
            result[name] = getattr(model, name)

    result["overrides"] = overrides
    return result

def _load_model(session: Session, model_id: int) -> RefDeviceModel:
    """Загружает модель прибора или 404."""
    model = session.get(RefDeviceModel, model_id)
    if model is None:
        raise RefNotFound(f"Модель прибора #{model_id} не найдена")
    return model

def _model_for(session: Session, device: Device) -> RefDeviceModel | None:
    """Модель прибора (None — черновик)."""
    if device.ref_device_model_id is None:
        return None
    return _load_model(session, device.ref_device_model_id)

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

    models: dict[int, RefDeviceModel] = {}
    for d in devices:
        mid = d.ref_device_model_id
        if mid is not None and mid not in models:
            models[mid] = _load_model(session, mid)

    return [
        device_to_dict(d, models.get(d.ref_device_model_id) if d.ref_device_model_id else None)
        for d in devices
    ], total

def get_item(session: Session, item_id: int) -> dict:
    """Один прибор по id; эффективные значения."""
    device = _get_device(session, item_id)
    return device_to_dict(device, _model_for(session, device))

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
    session: Session, project_id: int, tag: str, exclude_id: int | None
) -> None:
    """Предварительная проверка уникальности tag в рамках проекта."""
    stmt = select(Device.id).where(
        Device.project_id == project_id,
        Device.tag == tag
    )
    if exclude_id is not None:
        stmt = stmt.where(Device.id != exclude_id)
    if session.scalar(stmt.limit(1)) is not None:
        raise RefDuplicateError(
            f"Прибор с tag={tag!r} уже существует в этом проекте",
            {"unique": ["project_id", "tag"], "values": {"tag": tag}},
        )

# ---------------------------------------------------------------------------
# Синхронизация сигналов при смене модели (§7.3 REG-ARCH-db.md)
# ---------------------------------------------------------------------------

def preview_model_change(
    session: Session, device_id: int, new_model_id: int | None
) -> dict:
    """Возвращает превью изменений сигналов при смене модели.

    new_model_id = None означает сброс модели в черновик (все сигналы будут удалены).
    """
    device = _get_device(session, device_id)
    current_signals = {
        s.position: s for s in session.scalars(
            select(Signal).where(Signal.device_id == device_id)
        ).all()
    }

    if new_model_id is None:
        return {
            "to_delete": list(current_signals.keys()),
            "to_create": [],
            "to_keep": [],
        }

    new_templates = {
        t.position: t for t in session.scalars(
            select(RefDeviceModelSignal).where(
                RefDeviceModelSignal.ref_device_model_id == new_model_id
            )
        ).all()
    }

    to_delete = []
    to_create = []
    to_keep = []

    for position, signal in current_signals.items():
        if position not in new_templates:
            to_delete.append(position)
        else:
            to_keep.append(position)

    for position in new_templates:
        if position not in current_signals:
            to_create.append(position)

    return {
        "to_delete": to_delete,
        "to_create": to_create,
        "to_keep": to_keep,
    }

def apply_model_change(
    session: Session, 
    device_id: int, 
    new_model_id: int | None, 
    reset_fields: list[str] | None,
    user: str = DEFAULT_USER
) -> dict:
    """Применяет смену модели и синхронизирует сигналы.

    reset_fields: список полей сигнала, которые нужно сбросить к значениям 
    из нового шаблона (или в NULL, если в шаблоне их нет). 
    Допустимые значения: "electrical_implementation_id", "setpoint_level_id", 
    "setpoint_value", "control_system_id".
    """
    device = _get_device(session, device_id)
    preview = preview_model_change(session, device_id, new_model_id)

    # 1. Удаляем сигналы, отсутствующие в новом шаблоне
    if preview["to_delete"]:
        session.execute(
            delete(Signal).where(
                Signal.device_id == device_id,
                Signal.position.in_(preview["to_delete"])
            )
        )

    # 2. Обновляем или создаем сигналы
    now = datetime.now(timezone.utc)
    reset_fields = set(reset_fields or [])
    valid_reset_fields = {
        "electrical_implementation_id", "setpoint_level_id", 
        "setpoint_value", "control_system_id"
    }
    if not reset_fields.issubset(valid_reset_fields):
        raise RefValidationError(
            f"Недопустимые поля для сброса: {reset_fields - valid_reset_fields}",
            {"field": "reset_fields"},
        )

    templates = {}
    if new_model_id is not None:
        templates = {
            t.position: t for t in session.scalars(
                select(RefDeviceModelSignal).where(
                    RefDeviceModelSignal.ref_device_model_id == new_model_id
                )
            ).all()
        }

    for position in preview["to_keep"] + preview["to_create"]:
        template = templates.get(position)
        
        # Проверяем, существует ли сигнал (для to_keep он есть, для to_create — нет)
        signal = session.scalar(
            select(Signal).where(
                Signal.device_id == device_id,
                Signal.position == position
            )
        )

        if signal is None:
            # Создаем новый сигнал из шаблона
            signal = Signal(
                project_id=device.project_id,
                device_id=device.id,
                position=position,
                electrical_implementation_id=template.electrical_implementation_id if template else None,
                setpoint_level_id=None,
                setpoint_value=None,
                target_cabinet_id=None,
                control_system_id=None,
                created_by=user,
                created_at=now,
                updated_by=user,
                updated_at=now,
            )
            session.add(signal)
        else:
            # Сбрасываем указанные поля к значениям из шаблона (или в NULL)
            if "electrical_implementation_id" in reset_fields:
                signal.electrical_implementation_id = template.electrical_implementation_id if template else None
            if "setpoint_level_id" in reset_fields:
                signal.setpoint_level_id = None
            if "setpoint_value" in reset_fields:
                signal.setpoint_value = None
            if "control_system_id" in reset_fields:
                signal.control_system_id = None
            
            signal.updated_by = user
            signal.updated_at = now

    # 3. Обновляем модель прибора
    device.ref_device_model_id = new_model_id
    device.updated_by = user
    device.updated_at = now

    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise _integrity_exception(exc, operation="update") from exc
    
    session.commit()
    session.refresh(device)
    return device_to_dict(device, _model_for(session, device))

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
    """Создаёт прибор.

    Если ref_device_model_id задан — сигналы создаются сразу по шаблону модели.
    Если NULL — прибор-черновик, сигналы не создаются.
    """
    cleaned = _validate_payload(session, data, partial=False)
    
    # Для проверки уникальности tag нужен project_id
    if "project_id" not in cleaned:
        raise RefValidationError("Отсутствует обязательное поле: project_id", {"field": "project_id"})
        
    _check_tag_unique(session, cleaned["project_id"], cleaned["tag"], exclude_id=None)

    now = datetime.now(timezone.utc)
    device = Device(**cleaned)
    device.created_by = user
    device.created_at = now
    device.updated_by = user
    device.updated_at = now
    session.add(device)
    
    try:
        session.flush()
        # Если модель задана, сразу создаем сигналы
        if device.ref_device_model_id is not None:
            apply_model_change(session, device.id, device.ref_device_model_id, reset_fields=[], user=user)
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        race = _race_duplicate(exc, Device, values=cleaned)
        if race is not None:
            raise race from exc
        raise _integrity_exception(exc, operation="insert") from exc
        
    session.commit()
    session.refresh(device)

    return device_to_dict(device, _model_for(session, device))

def update_item(
    session: Session, item_id: int, data: dict, user: str = DEFAULT_USER
) -> dict:
    """Частичное обновление прибора.

    Примечание: для смены модели (ref_device_model_id) рекомендуется 
    использовать отдельный вызов apply_model_change, чтобы инженер мог 
    предварительно оценить изменения через preview_model_change.
    Если же ref_device_model_id передан здесь без reset_fields, 
    сигналы НЕ пересоздаются автоматически, чтобы избежать потери данных.
    """
    device = _get_device(session, item_id)

    cleaned = _validate_payload(session, data, partial=True)
    if not cleaned:
        raise RefValidationError("Нет полей для обновления")
        
    if "tag" in cleaned:
        _check_tag_unique(session, device.project_id, cleaned["tag"], exclude_id=device.id)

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

    return device_to_dict(device, _model_for(session, device))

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