"""JSON-провайдер Flask: datetime → ISO 8601 (RFC 3339).

Дефолтный DefaultJSONProvider сериализует datetime через http_date
(RFC 822, точность до секунд, всегда GMT) — это историческое решение
Flask, не подходящее для REST API. Провайдер заменяет его на
isoformat(): микросекунды, явное смещение (+00:00), нативный парсинг
в JS/Python/Java/Go.

Подключается в create_app(): app.json = ISO8601JSONProvider(app).
"""

from datetime import date, datetime

from flask.json.provider import DefaultJSONProvider


class ISO8601JSONProvider(DefaultJSONProvider):
    """Сериализует datetime/date в ISO 8601."""

    @staticmethod
    def default(o):
        if isinstance(o, (datetime, date)):
            return o.isoformat()
        return DefaultJSONProvider.default(o)