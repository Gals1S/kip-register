"""Сервис сигналов Register (GET/PUT, без POST/DELETE).

Сигнал жёстко привязан к прибору и его модели (CORE-ADR-014):
создаётся/удаляется только при назначении или смене модели прибора
(devices/service.py). Здесь — чтение списка с наследованием от
ref_device_model_signal и редактирование переопределяемых полей.

Наследуемое поле: electrical_implementation_id — NULL в сигнале = «из шаблона модели».
Уставки (setpoint_level_id, setpoint_value) — НЕ наследуются, NULL = не заполнено.
control_system_id — НЕ наследуется, NULL = не заполнено.
target_cabinet_id — НЕ наследуется, NULL = черновик.

PUT: изменяемые поля — electrical_implementation_id, setpoint_level_id,
setpoint_value, control_system_id, target_cabinet_id. position и device_id неизменяемы.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from kip_register.db.device import Device
from kip_register.db.model_signal import RefDeviceModelSignal
from kip_register.db.signal import Signal
from kip_register.refs.exceptions import (
    RefError,
    RefFKError,
    RefNotFound,
    RefValidationError,
)
from kip_register.refs.registry import REFS_BY_URL

DEFAULT_USER = "system"
MAX_INTEGER_ID = 2_147_483_647

# Наследуемое от ref_device_model_signal поле.
INHERITED_FIELDS: tuple[str, ...] = (
    "electrical_implementation_id",
)

# Изменяемые через PUT (порядок = порядок проверок).
EDITABLE_FIELDS: tuple[str, ...] = (
    "electrical_implementation_id",
    "setpoint_level_id",
    "setpoint_value",
    "control_system_id",
    "target_cabinet_id",
)

@dataclass(frozen=True)
class FieldSpec:
    """Описание изменяемого поля сигнала."""

    name: str
    kind: str  # "int" | "numeric" | "fk"
    ref: str | None = None  # URL справочника для FK

EDITABLE_SPECS: tuple[FieldSpec, ...] = (
    FieldSpec("electrical_implementation_id", "fk", ref="electrical-implementation"),
    FieldSpec("setpoint_level_id", "fk", ref="setpoint-level"),
    FieldSpec("setpoint_value", "numeric"),
    FieldSpec("control_system_id", "fk", ref="control-system"),
    FieldSpec("target_cabinet_id", "fk", ref="cabinet"),
)

SPECS_BY_NAME: dict[str, FieldSpec] = {s.name: s for s in EDITABLE_SPECS}

# ---------------------------------------------------------------------------
# Сериализация
# ---------------------------------------------------------------------------

def signal_to_dict(
    signal: Signal, template: RefDeviceModelSignal | None
) -> dict:
    """Сериализует сигнал: эффективные значения + overrides.

    template — ref_device_model_signal того же position в модели прибора
    (None — если шаблон не найден; тогда наследовать нечего).
    """
    result = {col.name: getattr(signal, col.name) for col in signal.__table__.columns}

    overrides: list[str] = []
    for name in INHERITED_FIELDS:
        raw = getattr(signal, name)
        if raw is not None:
            overrides.append(name)
        elif template is not None:
            result[name] = getattr(template, name)

    result["overrides"] = overrides
    return result

def _get_signal(session: Session, signal_id: int) -> Signal:
    """Загружает сигнал или 404 (с guard диапазона INTEGER)."""
    if signal_id < 1 or signal_id > MAX_INTEGER_ID:
        raise RefNotFound(f"Сигнал #{signal_id} не найден")
    signal = session.get(Signal, signal_id)
    if signal is None:
        raise RefNotFound(f"Сигнал #{signal_id} не найден")
    return signal

def _get_device(session: Session, device_id: int) -> Device:
    """Загружает прибор или 404 (с guard диапазона INTEGER)."""
    if device_id < 1 or device_id > MAX_INTEGER_ID:
        raise RefNotFound(f"Прибор #{device_id} не найден")
    device = session.get(Device, device_id)
    if device is None:
        raise RefNotFound(f"Прибор #{device_id} не найден")
    return device

def _templates_by_position(
    session: Session, device: Device
) -> dict[str, RefDeviceModelSignal]:
    """Шаблоны сигналов модели прибора по position.

    Пустой словарь — у прибора нет модели (черновик) или у модели
    нет состава сигналов.
    """
    if device.ref_device_model_id is None:
        return {}
    templates = session.scalars(
        select(RefDeviceModelSignal).where(
            RefDeviceModelSignal.ref_device_model_id == device.ref_device_model_id
        )
    ).all()
    return {t.position: t for t in templates}

# ---------------------------------------------------------------------------
# Чтение
# ---------------------------------------------------------------------------

def list_for_device(
    session: Session, device_id: int
) -> tuple[list[dict], int]:
    """Список сигналов прибора с эффективными значениями.

    Нет модели (черновик) — items = [], total = 0.
    """
    device = _get_device(session, device_id)
    templates = _templates_by_position(session, device)

    signals = list(
        session.scalars(
            select(Signal)
            .where(Signal.device_id == device_id)
            .order_by(Signal.position)
        ).all()
    )
    items = [signal_to_dict(s, templates.get(s.position)) for s in signals]
    return items, len(items)

def get_item(session: Session, signal_id: int) -> dict:
    """Один сигнал по id с эффективными значениями."""
    signal = _get_signal(session, signal_id)
    device = session.get(Device, signal.device_id)
    templates = _templates_by_position(session, device) if device else {}
    return signal_to_dict(signal, templates.get(signal.position))

# ---------------------------------------------------------------------------
# Валидация
# ---------------------------------------------------------------------------

def _validate_payload(session: Session, data: dict) -> dict:
    """Проверяет тело PUT; возвращает очищенный словарь изменяемых полей.

    position, device_id и любые другие поля — unknown (400):
    позиция задаётся шаблоном модели и на приборе не меняется.
    """
    if not isinstance(data, dict):
        raise RefValidationError("Тело запроса должно быть JSON-объектом")

    unknown = sorted(set(data) - set(SPECS_BY_NAME))
    if unknown:
        raise RefValidationError(
            f"Неизвестные поля: {', '.join(unknown)}",
            {"fields": unknown},
        )

    cleaned: dict = {}
    for spec in EDITABLE_SPECS:
        if spec.name not in data:
            continue
        value = data[spec.name]
        if value is None:
            cleaned[spec.name] = None
            continue
        cleaned[spec.name] = _validate_value(session, spec, value)

    return cleaned

def _validate_value(session: Session, spec: FieldSpec, value) -> object:
    """Проверяет значение одного поля."""
    if spec.kind == "numeric":
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise RefValidationError(
                f"Поле {spec.name} должно быть числом",
                {"field": spec.name},
            )
        return Decimal(str(value))

    if spec.kind == "fk":
        if isinstance(value, bool) or not isinstance(value, int):
            raise RefValidationError(
                f"Поле {spec.name} должно быть целым числом (id)",
                {"field": spec.name},
            )
        target_model = REFS_BY_URL[spec.ref].model  # type: ignore[index]
        exists = session.get(target_model, value)
        if exists is None:
            raise RefFKError(
                f"Поле {spec.name}: запись {spec.ref}#{value} не найдена",
                {"field": spec.name, "ref": spec.ref, "id": value},
            )
        return value

    raise RefError(f"Неизвестный тип поля: {spec.kind}")

# ---------------------------------------------------------------------------
# Запись
# ---------------------------------------------------------------------------

def update_item(
    session: Session, signal_id: int, data: dict, user: str = DEFAULT_USER
) -> dict:
    """Обновляет переопределяемые поля сигнала.

    null — сброс override (для electrical_implementation_id) или NULL (остальные).
    position/device_id — unknown (400). updated_at выставляется явно.
    """
    signal = _get_signal(session, signal_id)
    cleaned = _validate_payload(session, data)
    if not cleaned:
        raise RefValidationError("Нет полей для обновления")

    for name, value in cleaned.items():
        setattr(signal, name, value)
    signal.updated_by = user
    signal.updated_at = datetime.now(timezone.utc)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise RefValidationError(
            "Нарушение целостности данных при обновлении сигнала"
        ) from exc
    session.commit()
    session.refresh(signal)

    device = session.get(Device, signal.device_id)
    templates = _templates_by_position(session, device) if device else {}
    return signal_to_dict(signal, templates.get(signal.position))