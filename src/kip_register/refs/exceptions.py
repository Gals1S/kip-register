"""Исключения доменного слоя справочников.

Сервис CRUD бросает эти исключения; API-слой (api/errors.py)
переводит их в HTTP-коды. Доменный слой не знает про Flask.
"""


class RefError(Exception):
    """Базовая ошибка работы со справочниками."""

    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class RefNotFound(RefError):
    """Запись не найдена (404)."""


class RefUnknown(RefError):
    """Неизвестный справочник (400)."""


class RefValidationError(RefError):
    """Ошибка валидации входных данных (400)."""


class RefFKError(RefValidationError):
    """Ссылка на несуществующую запись (400)."""


class RefDuplicateError(RefError):
    """Нарушение уникальности (409)."""


class RefInUseError(RefError):
    """Удаление записи, на которую ссылаются (409)."""