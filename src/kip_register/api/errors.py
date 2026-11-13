"""Обработчики ошибок API Register.

Переводят доменные исключения (refs.exceptions) в JSON-ответы
с HTTP-кодами. Зарегистрированы в create_app().
"""

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from kip_register.refs.exceptions import (
    RefDuplicateError,
    RefError,
    RefInUseError,
    RefNotFound,
    RefUnknown,
    RefValidationError,
)


def _payload(exc: RefError, code: int):
    body = {"error": exc.message}
    if exc.details:
        body["details"] = exc.details
    return jsonify(body), code


def register_error_handlers(app: Flask) -> None:
    """Регистрирует обработчики ошибок на приложении."""

    @app.errorhandler(RefUnknown)
    def _unknown(exc: RefUnknown):
        return _payload(exc, 400)

    @app.errorhandler(RefValidationError)
    def _validation(exc: RefValidationError):
        return _payload(exc, 400)

    @app.errorhandler(RefNotFound)
    def _not_found(exc: RefNotFound):
        return _payload(exc, 404)

    @app.errorhandler(RefDuplicateError)
    def _duplicate(exc: RefDuplicateError):
        return _payload(exc, 409)

    @app.errorhandler(RefInUseError)
    def _in_use(exc: RefInUseError):
        return _payload(exc, 409)

    @app.errorhandler(RefError)
    def _ref_error(exc: RefError):
        return _payload(exc, 400)

    @app.errorhandler(HTTPException)
    def _http(exc: HTTPException):
        return jsonify({"error": exc.description}), exc.code

    @app.errorhandler(Exception)
    def _unexpected(exc: Exception):
        app.logger.exception("Необработанная ошибка: %s", exc)
        return jsonify({"error": "Внутренняя ошибка сервера"}), 500