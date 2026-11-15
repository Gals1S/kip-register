"""Сигнал (уровень 3), см. REG-ARCH-db.md, раздел 6.

Сигнал — часть прибора. Позиция задаётся составом стандарта;
на уровне 3 не меняется. Переопределяемые поля: NULL — из стандарта.
Система управления nullable (CORE-ADR-014): при автосоздании сигналов
по шаблону стандарта — NULL, заполняется инженером вручную.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class Signal(Base):
    """Сигнал прибора."""

    __tablename__ = "signal"
    __table_args__ = (
        UniqueConstraint("device_id", "position", name="uq_signal_device_position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(
        ForeignKey("device.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[str] = mapped_column(String(20), nullable=False)

    # Переопределяемые поля: NULL — из стандарта.
    electrical_implementation_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_electrical_implementation.id"), nullable=True
    )
    setpoint_level_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_setpoint_level.id"), nullable=True
    )
    setpoint_value: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)

    # Система управления: не наследуется; NULL при автосоздании,
    # заполняется вручную (CORE-ADR-014).
    control_system_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_control_system.id"), nullable=True
    )

    # Аудит последнего изменения.
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_by: Mapped[str] = mapped_column(String(100), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)