"""Миксины моделей Register.

AuditMixin — поля аудита последнего изменения. Добавляются во все
таблицы, где нужна отметка «кто и когда» (18 справочников, device,
signal, segment). Полная история изменений миксин не даёт: для
справочников она не ведётся (CORE-ADR-013), для переопределений
прибора/сигнала — отдельные таблицы истории (REG-ADR-002).
"""

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column


class AuditMixin:
    """Поля аудита последнего изменения.

    created_by/updated_by: пока аутентификации нет — значение
    'system' (Python default для ORM и server_default для прямого
    SQL). Когда появится аутентификация, сервисный слой будет
    передавать фактического пользователя.

    created_at/updated_at: server_default=now() нужен для миграции
    существующих строк; ORM передаёт значения явно и перекрывает
    server_default.
    """

    created_by: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="system",
        server_default="system",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_by: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="system",
        server_default="system",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )