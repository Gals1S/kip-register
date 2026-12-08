"""HTTP-эндпоинты помещений Register.

Тонкий слой: разбор запроса, вызов сервиса, JSON-ответ.
Логика — в rooms.service; ошибки обрабатываются глобальными обработчиками в api.errors.
"""

from flask import Blueprint, g, jsonify, request

from kip_register.rooms import service
from kip_register.refs.exceptions import RefValidationError

bp = Blueprint("rooms", __name__, url_prefix="/api/rooms")

def _current_user() -> str:
    """Текущий пользователь для аудита (заглушка)."""
    return service.DEFAULT_USER

def _session():
    """Получение текущей сессии БД из контекста Flask."""
    return g.db_session

def _parse_int_arg(name: str):
    """Парсинг целочисленного аргумента из query-параметров."""
    raw = request.args.get(name)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        raise RefValidationError(
            f"Параметр {name} должен быть целым числом", {"field": name}
        )

@bp.get("")
def list_items():
    """Список помещений с пагинацией и фильтрацией по проекту."""
    project_id = _parse_int_arg("project_id")
    limit = _parse_int_arg("limit")
    offset = _parse_int_arg("offset") or 0
    items, total = service.list_items(_session(), project_id=project_id, limit=limit, offset=offset)
    return jsonify({"items": items, "total": total}), 200

@bp.post("")
def create_item():
    """Создание помещения."""
    data = request.get_json(silent=True)
    result = service.create_item(_session(), data, user=_current_user())
    return jsonify(result), 201

@bp.get("/<int:item_id>")
def get_item(item_id: int):
    """Получение одного помещения по id."""
    result = service.get_item(_session(), item_id)
    return jsonify(result), 200

@bp.put("/<int:item_id>")
def update_item(item_id: int):
    """Частичное обновление помещения."""
    data = request.get_json(silent=True)
    result = service.update_item(_session(), item_id, data, user=_current_user())
    return jsonify(result), 200

@bp.delete("/<int:item_id>")
def delete_item(item_id: int):
    """Удаление помещения (блокируется, если на него ссылаются узлы)."""
    service.delete_item(_session(), item_id)
    return "", 204