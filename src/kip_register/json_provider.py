"""JSON-провайдер Flask: datetime → ISO 8601 UTC, Decimal → float.

Дефолтный DefaultJSONProvider сериализует datetime через http_date
(RFC 822, точность до секунд, всегда GMT) — это историческое решение
Flask, не подходящее для REST API. Провайдер заменяет его на
isoformat(): микросекунды, явное смещение, нативный парсинг
в JS/Python/Java/Go.

Контракт требует смещение +00:00 (REG-CONTRACT-devices.md, раздел 1).
psycopg3 возвращает timestamptz с локальной зоной процесса, поэтому
datetime с tzinfo приводится к UTC перед isoformat(); иначе сервер
в UTC+3 отдаёт +03:00 (REG-REPORT-002, находка №1). datetime без
tzinfo (naive) отдаётся как есть — не должно встречаться, поля
timestamptz в БД.

Decimal (Numeric в PostgreSQL) не сериализуется дефолтным провайдером;
возвращаем float. Для денежных величин потеря точности была бы
проблемой, для измеряемых величин (давление, температура, диапазон)
float достаточен.

Подключается в create_app(): app.json = ISO8601JSONProvider(app).
"""

from datetime import date, datetime, timezone
from decimal import Decimal

from flask.json.provider import DefaultJSONProvider


class ISO8601JSONProvider(DefaultJSONProvider):
    """Сериализует datetime в ISO 8601 UTC, date в ISO 8601, Decimal в float."""

    @staticmethod
    def default(o):
        if isinstance(o, datetime):
            if o.tzinfo is not None:
                return o.astimezone(timezone.utc).isoformat()
            return o.isoformat()
        if isinstance(o, date):
            return o.isoformat()
        if isinstance(o, Decimal):
            return float(o)
        return DefaultJSONProvider.default(o)