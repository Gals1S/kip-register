"""HTTP-эндпоинты справочников Register.

Тонкий слой: разбор запроса, вызов сервиса, JSON-ответ.
Логика — в refs.service; ошибки — в api.errors.

Эндпоинты:
  GET    /api/refs                    — список справочников и их полей
  GET    /api/refs/<ref>              — список записей (?limit=&offset=)
  POST   /api/refs/<ref>              — создание
  GET    /api/refs/<ref>/<item_id>    — одна запись
  PUT    /api/refs/<ref>/<item_id>    — обновление
  DELETE /api/refs/<ref>/<item_id>    — удаление
"""

from flask import Blueprint, g, jsonify, request

from kip_register.refs import service
from kip_register.refs.registry import REFS

bp = Blueprint("refs", __name__, url_prefix="/api/refs")


def _current_user() -> str:
    """Текущий пользователь для аудита.

    Аутентификации пока нет — заглушка 'system' (CORE-ADR-013).
    Точка замены: когда появится аутентификация, вернуть фактического
    пользователя.
    """
    return service.DEFAULT_USER


def _session():
    return g.db_session


def _parse_int_arg(name: str):
    raw = request.args.get(name)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        from kip_register.refs.exceptions import RefValidationError

        raise RefValidationError(
            f"Параметр {name} должен быть целым числом", {"field": name}
        )


@bp.get("")
def list_refs():
    """Список справочников и их полей (метаданные для клиента)."""
    result = []
    for spec in REFS:
        result.append(
            {
                "url": spec.url,
                "table": spec.model.__tablename__,
                "fields": [
                    {
                        "name": f.name,
                        "kind": f.kind,
                        "required": f.required,
                        "max_length": f.max_length,
                        "ref": f.ref,
                    }
                    for f in spec.fields
                ],
                "unique": [list(group) for group in spec.unique],
            }
        )
    return jsonify({"refs": result}), 200


@bp.get("/<ref>")
def list_items(ref: str):
    """Список записей справочника с пагинацией."""
    limit = _parse_int_arg("limit")
    offset = _parse_int_arg("offset") or 0
    result = service.list_items(_session(), ref, limit=limit, offset=offset)
    return (
        jsonify(
            {
                "items": [service.to_dict(obj) for obj in result.items],
                "total": result.total,
            }
        ),
        200,
    )


@bp.post("/<ref>")
def create_item(ref: str):
    """Создание записи справочника."""
    data = request.get_json(silent=True)
    obj = service.create_item(_session(), ref, data, user=_current_user())
    return jsonify(service.to_dict(obj)), 201


@bp.get("/<ref>/<int:item_id>")
def get_item(ref: str, item_id: int):
    """Одна запись по id."""
    obj = service.get_item(_session(), ref, item_id)
    return jsonify(service.to_dict(obj)), 200


@bp.put("/<ref>/<int:item_id>")
def update_item(ref: str, item_id: int):
    """Обновление записи."""
    data = request.get_json(silent=True)
    obj = service.update_item(_session(), ref, item_id, data, user=_current_user())
    return jsonify(service.to_dict(obj)), 200


@bp.delete("/<ref>/<int:item_id>")
def delete_item(ref: str, item_id: int):
    """Удаление записи."""
    service.delete_item(_session(), ref, item_id)
    return "", 204