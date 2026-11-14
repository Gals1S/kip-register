"""JSON-провайдер Flask: datetime → ISO 8601, Decimal → float.

Дефолтный DefaultJSONProvider сериализует datetime через http_date
(RFC 822, точность до секунд, всегда GMT) — это историческое решение
Flask, не подходящее для REST API. Провайдер заменяет его на
isoformat(): микросекунды, явное смещение (+00:00), нативный парсинг
в JS/Python/Java/Go.

Decimal (Numeric в PostgreSQL) не сериализуется дефолтным провайдером;
возвращаем float. Для денежных величин потеря точности была бы
проблемой, для измеряемых величин (давление, температура, диапазон)
float достаточен.

Подключается в create_app(): app.json = ISO8601JSONProvider(app).
"""

from datetime import date, datetime
from decimal import Decimal

from flask.json.provider import DefaultJSONProvider


class ISO8601JSONProvider(DefaultJSONProvider):
    """Сериализует datetime/date в ISO 8601, Decimal в float."""

    @staticmethod
    def default(o):
        if isinstance(o, (datetime, date)):
            return o.isoformat()
        if isinstance(o, Decimal):
            return float(o)
        return DefaultJSONProvider.default(o)