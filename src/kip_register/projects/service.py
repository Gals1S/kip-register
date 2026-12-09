"""Сервисный слой для управления проектами.

Реализует бизнес-логику CRUD для сущности Project.
"""

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from kip_register.db.project import Project
from kip_register.refs.exceptions import (
    RefDuplicateError,
    RefError,
    RefNotFound,
    RefValidationError,
)

DEFAULT_USER = "system"
MAX_LIMIT = 10000
MAX_INTEGER_ID = 2_147_483_647

def _get_project(session: Session, project_id: int) -> Project:
    if project_id < 1 or project_id > MAX_INTEGER_ID:
        raise RefNotFound(f"Проект с id={project_id} не найден")
    project = session.get(Project, project_id)
    if project is None:
        raise RefNotFound(f"Проект с id={project_id} не найден")
    return project

def _validate_payload(data: dict, partial: bool) -> dict:
    if not isinstance(data, dict):
        raise RefValidationError("Тело запроса должно быть JSON-объектом")
    
    cleaned = {}
    allowed = {"code", "name", "tag_prefix"}
    
    unknown = sorted(set(data.keys()) - allowed)
    if unknown:
        raise RefValidationError("Неизвестные поля", {"fields": unknown})
        
    if not partial and "code" not in data:
        raise RefValidationError("Отсутствует обязательное поле: code", {"field": "code"})
    if not partial and "name" not in data:
        raise RefValidationError("Отсутствует обязательное поле: name", {"field": "name"})
        
    for field in ("code", "name", "tag_prefix"):
        if field in data:
            val = data[field]
            if val is None:
                if field in ("code", "name"):
                    raise RefValidationError(f"Поле {field} не может быть null", {"field": field})
                cleaned[field] = None
            elif not isinstance(val, str):
                raise RefValidationError(f"Поле {field} должно быть строкой", {"field": field})
            else:
                val = val.strip()
                if not val and field in ("code", "name"):
                    raise RefValidationError(f"Поле {field} не может быть пустым", {"field": field})
                if field == "code" and len(val) > 50:
                    raise RefValidationError("Поле code превышает 50 символов", {"field": "code"})
                if field == "name" and len(val) > 150:
                    raise RefValidationError("Поле name превышает 150 символов", {"field": "name"})
                if field == "tag_prefix" and len(val) > 20:
                    raise RefValidationError("Поле tag_prefix превышает 20 символов", {"field": "tag_prefix"})
                cleaned[field] = val
                
    return cleaned

def _project_to_dict(project: Project) -> dict:
    """Преобразование модели проекта в словарь для API."""
    now = datetime.now(timezone.utc).isoformat()
    return {
        "id": project.id,
        "code": project.code,
        "name": project.name,
        "tag_prefix": project.tag_prefix,
        "created_by": getattr(project, "created_by", DEFAULT_USER),
        "created_at": getattr(project, "created_at", now),
        "updated_by": getattr(project, "updated_by", DEFAULT_USER),
        "updated_at": getattr(project, "updated_at", now),
    }

def list_items(session: Session, limit: int | None, offset: int) -> tuple[list[dict], int]:
    if limit is not None:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0 or limit > MAX_LIMIT:
            raise RefValidationError("Параметр limit должен быть целым числом от 0 до 10000", {"field": "limit"})
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise RefValidationError("Параметр offset должен быть целым числом >= 0", {"field": "offset"})
        
    query = select(Project).order_by(Project.id)
    if offset:
        query = query.offset(offset)
    if limit is not None:
        query = query.limit(limit)
        
    items = session.scalars(query).all()
    total = session.scalar(select(func.count()).select_from(Project))
    
    return [_project_to_dict(p) for p in items], total

def get_item(session: Session, project_id: int) -> dict:
    project = _get_project(session, project_id)
    return _project_to_dict(project)

def create_item(session: Session, data: dict, user: str = DEFAULT_USER) -> dict:
    cleaned = _validate_payload(data, partial=False)
    
    project = Project(
        code=cleaned["code"],
        name=cleaned["name"],
        tag_prefix=cleaned.get("tag_prefix"),
    )
    if hasattr(project, "created_by"):
        project.created_by = user
        project.created_at = datetime.now(timezone.utc)
        project.updated_by = user
        project.updated_at = datetime.now(timezone.utc)
        
    session.add(project)
    
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if "uq_project_code" in str(exc.orig) or "project.code" in str(exc.orig).lower():
            raise RefDuplicateError(
                "Дубликат значения code",
                {"unique": ["code"], "values": {"code": cleaned["code"]}},
            )
        raise RefError("Ошибка целостности данных") from exc
        
    session.commit()
    session.refresh(project)
    return _project_to_dict(project)

def update_item(session: Session, project_id: int, data: dict, user: str = DEFAULT_USER) -> dict:
    project = _get_project(session, project_id)
    cleaned = _validate_payload(data, partial=True)
    
    if not cleaned:
        raise RefValidationError("Нет полей для обновления")
        
    for name, value in cleaned.items():
        setattr(project, name, value)
        
    if hasattr(project, "updated_by"):
        project.updated_by = user
        project.updated_at = datetime.now(timezone.utc)
    
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if "uq_project_code" in str(exc.orig) or "project.code" in str(exc.orig).lower():
            raise RefDuplicateError(
                "Дубликат значения code",
                {"unique": ["code"], "values": {"code": cleaned.get("code", project.code)}},
            )
        raise RefError("Ошибка целостности данных") from exc
        
    session.commit()
    session.refresh(project)
    return _project_to_dict(project)

def delete_item(session: Session, project_id: int) -> None:
    project = _get_project(session, project_id)
    session.delete(project)
    session.commit()