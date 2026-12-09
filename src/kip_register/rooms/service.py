"""Сервисный слой для управления помещениями.

Реализует бизнес-логику CRUD для сущности Room.
"""

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from kip_register.db.project import Project
from kip_register.db.room import Room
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

def _get_room(session: Session, room_id: int) -> Room:
    # REG-010-002: защита от NumericValueOutOfRange в БД
    if room_id < 1 or room_id > MAX_INTEGER_ID:
        raise RefNotFound(f"Помещение с id={room_id} не найдено")
    room = session.get(Room, room_id)
    if room is None:
        raise RefNotFound(f"Помещение с id={room_id} не найдено")
    return room

def _validate_payload(session: Session, data: dict, partial: bool, existing_room: Room | None = None) -> dict:
    if not isinstance(data, dict):
        raise RefValidationError("Тело запроса должно быть JSON-объектом")
    
    cleaned = {}
    allowed = {
        "project_id", "number", "name", "deck", "construction_area",
        "required_ip_rating_id", "required_ex_marking_id", "required_climate_rating_id"
    }
    
    unknown = sorted(set(data.keys()) - allowed)
    if unknown:
        raise RefValidationError("Неизвестные поля", {"fields": unknown})
        
    if not partial and "project_id" not in data:
        raise RefValidationError("Отсутствует обязательное поле: project_id", {"field": "project_id"})
    if not partial and "number" not in data:
        raise RefValidationError("Отсутствует обязательное поле: number", {"field": "number"})
    if not partial and "name" not in data:
        raise RefValidationError("Отсутствует обязательное поле: name", {"field": "name"})
        
    for field in allowed:
        if field not in data:
            continue
            
        val = data[field]
        
        # REG-GAP-002: project_id, deck и construction_area неизменяемы после создания
        if partial and existing_room is not None and field in ("deck", "construction_area", "project_id"):
            raise RefValidationError(
                f"Поле {field} нельзя изменить после создания", 
                {"field": field}
            )
            
        if val is None:
            if field in ("project_id", "number", "name"):
                raise RefValidationError(f"Поле {field} не может быть null", {"field": field})
            cleaned[field] = None
        elif field == "project_id":
            if not isinstance(val, int) or isinstance(val, bool):
                raise RefValidationError(f"Поле {field} должно быть целым числом", {"field": field})
            cleaned[field] = val
        elif field in ("required_ip_rating_id", "required_ex_marking_id", "required_climate_rating_id"):
            if not isinstance(val, int) or isinstance(val, bool):
                raise RefValidationError(f"Поле {field} должно быть целым числом", {"field": field})
            cleaned[field] = val
        elif isinstance(val, str):
            val = val.strip()
            if not val and field in ("number", "name"):
                raise RefValidationError(f"Поле {field} не может быть пустым", {"field": field})
            
            max_lens = {"number": 20, "name": 100, "deck": 50, "construction_area": 50}
            if field in max_lens and len(val) > max_lens[field]:
                raise RefValidationError(
                    f"Поле {field} превышает {max_lens[field]} символов", 
                    {"field": field}
                )
            cleaned[field] = val
        else:
            raise RefValidationError(f"Поле {field} имеет неверный тип", {"field": field})

    # REG-010-003: явная проверка существования FK записей до записи в БД
    if "project_id" in cleaned and cleaned["project_id"] is not None:
        if session.get(Project, cleaned["project_id"]) is None:
            raise RefFKError(
                f"Поле project_id: запись project#{cleaned['project_id']} не найдена",
                {"field": "project_id", "ref": "project", "id": cleaned["project_id"]}
            )
    
    for fk_field in ("required_ip_rating_id", "required_ex_marking_id", "required_climate_rating_id"):
        if fk_field in cleaned and cleaned[fk_field] is not None:
            ref_name = fk_field.replace("_id", "").replace("required_", "").replace("_", "-")
            target_model = REFS_BY_URL[ref_name].model
            if session.get(target_model, cleaned[fk_field]) is None:
                raise RefFKError(
                    f"Поле {fk_field}: запись {ref_name}#{cleaned[fk_field]} не найдена",
                    {"field": fk_field, "ref": ref_name, "id": cleaned[fk_field]}
                )
            
    return cleaned

def _room_to_dict(room: Room) -> dict:
    """Преобразование модели помещения в словарь для API."""
    now = datetime.now(timezone.utc).isoformat()
    return {
        "id": room.id,
        "project_id": room.project_id,
        "number": room.number,
        "name": room.name,
        "deck": room.deck,
        "construction_area": room.construction_area,
        "required_ip_rating_id": room.required_ip_rating_id,
        "required_ex_marking_id": room.required_ex_marking_id,
        "required_climate_rating_id": room.required_climate_rating_id,
        "created_by": getattr(room, "created_by", DEFAULT_USER),
        "created_at": getattr(room, "created_at", now),
        "updated_by": getattr(room, "updated_by", DEFAULT_USER),
        "updated_at": getattr(room, "updated_at", now),
    }

def list_items(session: Session, project_id: int | None, limit: int | None, offset: int) -> tuple[list[dict], int]:
    if limit is not None:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0 or limit > MAX_LIMIT:
            raise RefValidationError("Параметр limit должен быть целым числом от 0 до 10000", {"field": "limit"})
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise RefValidationError("Параметр offset должен быть целым числом >= 0", {"field": "offset"})
        
    query = select(Room)
    if project_id is not None:
        query = query.where(Room.project_id == project_id)
    query = query.order_by(Room.id)
    
    # REG-010-001: offset применяется независимо от наличия limit
    if offset:
        query = query.offset(offset)
    if limit is not None:
        query = query.limit(limit)
        
    items = session.scalars(query).all()
    
    count_query = select(func.count()).select_from(Room)
    if project_id is not None:
        count_query = count_query.where(Room.project_id == project_id)
    total = session.scalar(count_query)
    
    return [_room_to_dict(r) for r in items], total

def get_item(session: Session, room_id: int) -> dict:
    room = _get_room(session, room_id)
    return _room_to_dict(room)

def create_item(session: Session, data: dict, user: str = DEFAULT_USER) -> dict:
    cleaned = _validate_payload(session, data, partial=False)
    
    room = Room(**cleaned)
    if hasattr(room, "created_by"):
        room.created_by = user
        room.created_at = datetime.now(timezone.utc)
        room.updated_by = user
        room.updated_at = datetime.now(timezone.utc)
        
    session.add(room)
    
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if "uq_room_project_number" in str(exc.orig) or "room.project_id" in str(exc.orig).lower():
            raise RefDuplicateError(
                "Дубликат значения (project_id, number)",
                {"unique": ["project_id", "number"], "values": {"project_id": cleaned["project_id"], "number": cleaned["number"]}},
            )
        raise RefError("Ошибка целостности данных") from exc
        
    session.commit()
    session.refresh(room)
    return _room_to_dict(room)

def update_item(session: Session, room_id: int, data: dict, user: str = DEFAULT_USER) -> dict:
    room = _get_room(session, room_id)
    cleaned = _validate_payload(session, data, partial=True, existing_room=room)
    
    if not cleaned:
        raise RefValidationError("Нет полей для обновления")
        
    for name, value in cleaned.items():
        setattr(room, name, value)
        
    if hasattr(room, "updated_by"):
        room.updated_by = user
        room.updated_at = datetime.now(timezone.utc)
    
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if "uq_room_project_number" in str(exc.orig) or "room.project_id" in str(exc.orig).lower():
            raise RefDuplicateError(
                "Дубликат значения (project_id, number)",
                {"unique": ["project_id", "number"], "values": {"project_id": cleaned.get("project_id", room.project_id), "number": cleaned.get("number", room.number)}},
            )
        raise RefError("Ошибка целостности данных") from exc
        
    session.commit()
    session.refresh(room)
    return _room_to_dict(room)

def delete_item(session: Session, room_id: int) -> None:
    room = _get_room(session, room_id)
    session.delete(room)
    try:
        session.flush()
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        # Проверка на нарушение внешнего ключа (NO ACTION)
        if "violates foreign key constraint" in str(exc.orig).lower() or "restrict" in str(exc.orig).lower():
            raise RefInUseError(
                "Невозможно удалить помещение, на которое ссылаются узлы",
                {"code": "in_use", "message": "Невозможно удалить помещение, на которое ссылаются узлы"}
            )
        raise RefError("Ошибка целостности данных при удалении") from exc