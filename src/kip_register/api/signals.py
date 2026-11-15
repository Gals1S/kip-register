"""HTTP-эндпоинты сигналов Register.

Тонкий слой: разбор запроса, вызов сервиса, JSON-ответ.
Логика — в signals.service; ошибки — в api.errors.

Эндпоинты:
  GET /api/devices/<device_id>/signals — список сигналов прибора
  PUT /api/signals/<signal_id>         — обновление сигнала

POST/DELETE нет: сигналы создаются/удаляются только при пересоздании
по шаблону стандарта (devices/service.py, CORE-ADR-014).
"""

from flask import Blueprint, g, jsonify, request

from kip_register.signals import service

bp = Blueprint("signals", __name__)


def _current_user() -> str:
    """Текущий пользователь для аудита (заглушка до аутентификации)."""
    return service.DEFAULT_USER


def _session():
    return g.db_session


@bp.get("/api/devices/<int:device_id>/signals")
def list_for_device(device_id: int):
    """Список сигналов прибора (эффективные значения + overrides)."""
    items, total = service.list_for_device(_session(), device_id)
    return jsonify({"items": items, "total": total}), 200


@bp.put("/api/signals/<int:signal_id>")
def update_item(signal_id: int):
    """Обновление переопределяемых полей сигнала."""
    data = request.get_json(silent=True)
    result = service.update_item(
        _session(), signal_id, data, user=_current_user()
    )
    return jsonify(result), 200