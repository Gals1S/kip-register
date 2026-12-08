"""Фабрика Flask-приложения Register.

create_app() собирает приложение: подключение к БД, сессия на запрос,
blueprint справочников, обработчики ошибок, JSON-провайдер с ISO 8601.

Сессия SQLAlchemy живёт в течение запроса (g.db_session) и закрывается
в teardown_appcontext. Engine и sessionmaker хранятся в app.extensions.
"""

from flask import Flask, g

from kip_register.api.errors import register_error_handlers
from kip_register.api.refs import bp as refs_bp
from kip_register.api.devices import bp as devices_bp
from kip_register.api.signals import bp as signals_bp
from kip_register.api.projects import bp as projects_bp
from kip_register.api.rooms import bp as rooms_bp
from kip_register.db.session import create_db_engine, create_session_factory
from kip_register.json_provider import ISO8601JSONProvider


def create_app(database_url: str | None = None) -> Flask:
    """Создаёт и настраивает Flask-приложение.

    database_url — если задан, используется он (тесты); иначе
    строка подключения берётся из REGISTER_DATABASE_URL / .env.
    """
    app = Flask(__name__)
    app.json = ISO8601JSONProvider(app)

    if database_url is not None:
        engine = create_db_engine(database_url)
    else:
        engine = create_db_engine()
    app.extensions["db_engine"] = engine
    app.extensions["db_session_factory"] = create_session_factory(engine)

    @app.before_request
    def _open_session() -> None:
        g.db_session = app.extensions["db_session_factory"]()

    @app.teardown_appcontext
    def _close_session(exc: BaseException | None) -> None:
        session = g.pop("db_session", None)
        if session is not None:
            session.close()

    app.register_blueprint(refs_bp)
    app.register_blueprint(devices_bp)
    app.register_blueprint(signals_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(rooms_bp)
    register_error_handlers(app)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}, 200

    return app