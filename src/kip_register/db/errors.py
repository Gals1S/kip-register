"""Маппинг ограничений БД в коды ошибок API.

Системные имена ограничений (ck_..., fk_..., uq_..., pk_...) не должны
попадать в ответы API (CORE-TASK-005, П.2). Каждое известное ограничение
отображается в стабильный code и человекочитаемый message.

Неизвестное ограничение → integrity_error (не 500): API остаётся
предсказуемым, даже если в БД появилось новое ограничение без записи
в таблице.

CONSTRAINT_CODES — закрытый набор; пополняется при добавлении
ограничений в модели. Ключ — имя ограничения в БД (naming convention
из base.py).
"""

from sqlalchemy.exc import IntegrityError

# code → (message). code стабилен, message может уточняться.
CODES: dict[str, str] = {
    "range_error": "Значение range_max должно быть не меньше range_min",
    "value_error": "Значение вне допустимого диапазона",
    "reference_error": "Ссылка на несуществующую запись",
    "in_use": "Запись используется другими данными и не может быть удалена",
    "duplicate_id": "Запись с таким идентификатором уже существует",
    "integrity_error": "Нарушение целостности данных",
}

# Имя ограничения БД → code. Пополняется при новых CHECK/FK/PK.
CONSTRAINT_CODES: dict[str, str] = {
    # CHECK приборов
    "ck_device_range_max_ge_min": "range_error",
    # CHECK справочников
    "ck_ref_electrical_implementation_core_count_positive": "value_error",
}

# Префикс имени ограничения → code (для FK, PK и неизвестных CHECK).
PREFIX_CODES: dict[str, str] = {
    "fk_": "reference_error",  # при delete переопределяется на in_use
    "pk_": "duplicate_id",
    "ck_": "value_error",
}


def constraint_name(exc: IntegrityError) -> str:
    """Имя ограничения из IntegrityError (psycopg diag); '' если нет."""
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    if diag is not None and getattr(diag, "constraint_name", None):
        return diag.constraint_name
    return ""


def code_for_constraint(name: str, *, operation: str) -> str:
    """code для имени ограничения с учётом операции.

    operation: "insert" | "update" | "delete".
    FK при delete → in_use; иначе — reference_error.
    """
    if name in CONSTRAINT_CODES:
        return CONSTRAINT_CODES[name]
    for prefix, code in PREFIX_CODES.items():
        if name.startswith(prefix):
            if prefix == "fk_" and operation == "delete":
                return "in_use"
            return code
    return "integrity_error"


def details_for_constraint(name: str, *, operation: str) -> dict:
    """details вида {"code": ..., "message": ...} для имени ограничения."""
    code = code_for_constraint(name, operation=operation)
    return {"code": code, "message": CODES[code]}