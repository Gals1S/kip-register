"""HTTP-эндпоинты приборов Register.

Тонкий слой: разбор запроса, вызов сервиса, JSON-ответ.
Логика — в devices.service; ошибки — в api.errors.

Эндпоинты:
  GET    /api/devices                         — список (?limit=&offset=)
  POST   /api/devices                         — создание
  GET    /api/devices/<id>                    — один прибор
  PUT    /api/devices/<id>                    — обновление
  DELETE /api/devices/<id>                    — удаление
  GET    /api/devices/<id>/model-preview      — превью смены модели
  POST   /api/devices/<id>/change-model       — применение смены модели

GET/PUT возвращают эффективные значения (наследование + переопределение)
и список overrides.
"""

from flask import Blueprint, g, jsonify, request

from kip_register.devices import service
from kip_register.refs.exceptions import RefValidationError

bp = Blueprint("devices", __name__, url_prefix="/api/devices")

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
        raise RefValidationError(
            f"Параметр {name} должен быть целым числом", {"field": name}
        )

@bp.get("")
def list_items():
    """Список приборов с пагинацией."""
    limit = _parse_int_arg("limit")
    offset = _parse_int_arg("offset") or 0
    items, total = service.list_items(_session(), limit=limit, offset=offset)
    return jsonify({"items": items, "total": total}), 200

@bp.post("")
def create_item():
    """Создание прибора."""
    data = request.get_json(silent=True)
    result = service.create_item(_session(), data, user=_current_user())
    return jsonify(result), 201

@bp.get("/<int:item_id>")
def get_item(item_id: int):
    """Один прибор по id (эффективные значения)."""
    result = service.get_item(_session(), item_id)
    return jsonify(result), 200

@bp.put("/<int:item_id>")
def update_item(item_id: int):
    """Обновление прибора."""
    data = request.get_json(silent=True)
    result = service.update_item(
        _session(), item_id, data, user=_current_user()
    )
    return jsonify(result), 200

@bp.delete("/<int:item_id>")
def delete_item(item_id: int):
    """Удаление прибора."""
    service.delete_item(_session(), item_id)
    return "", 204

@bp.get("/<int:item_id>/model-preview")
def preview_model_change(item_id: int):
    """Превью изменений сигналов при смене модели прибора.
    
    Ожидаемый параметр запроса: ?new_model_id=<id> или ?new_model_id=null (для сброса в черновик).
    """
    raw_model_id = request.args.get("new_model_id")
    if raw_model_id is None:
        raise RefValidationError(
            "Отсутствует обязательный параметр new_model_id",
            {"field": "new_model_id"},
        )
    
    if raw_model_id.lower() == "null":
        new_model_id = None
    else:
        try:
            new_model_id = int(raw_model_id)
        except ValueError:
            raise RefValidationError(
                "Параметр new_model_id должен быть целым числом или 'null'",
                {"field": "new_model_id"},
            )
            
    result = service.preview_model_change(_session(), item_id, new_model_id)
    return jsonify(result), 200

@bp.post("/<int:item_id>/change-model")
def apply_model_change(item_id: int):
    """Применение смены модели прибора.
    
    Ожидаемое тело запроса:
    {
        "new_model_id": <int или null>,
        "reset_fields": ["electrical_implementation_id", "setpoint_level_id", ...] (опционально)
    }
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise RefValidationError("Тело запроса должно быть JSON-объектом")
        
    if "new_model_id" not in data:
        raise RefValidationError(
            "Отсутствует обязательное поле: new_model_id",
            {"field": "new_model_id"},
        )
        
    new_model_id = data["new_model_id"]
    reset_fields = data.get("reset_fields", [])
    
    result = service.apply_model_change(
        _session(), item_id, new_model_id, reset_fields, user=_current_user()
    )
    return jsonify(result), 200