"""Сигнал (уровень экземпляра), см. REG-ARCH-db.md, раздел 8.1.

Сигнал — часть прибора. Позиция задаётся шаблоном модели; на приборе не меняется.
Электрическая реализация: NULL — наследуется из шаблона модели.
Уставки (setpoint_level_id, setpoint_value) — ручной ввод, наследования нет.
Система управления — ручной ввод, NULL при автосоздании.
Шкаф назначения — обязательно для маршрутизации, NULL — черновик.
"""

from datetime import datetime, timezone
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
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    device_id: Mapped[int] = mapped_column(
        ForeignKey("device.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[str] = mapped_column(String(20), nullable=False)

    # Электрическая реализация: NULL — наследуется из шаблона модели.
    electrical_implementation_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_electrical_implementation.id"), nullable=True
    )
    
    # Уставки: ручной ввод, NULL — не заполнено (в шаблоне их нет).
    setpoint_level_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_setpoint_level.id"), nullable=True
    )
    setpoint_value: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)

    # Шкаф назначения: обязательно для маршрутизации, NULL — черновик.
    target_cabinet_id: Mapped[int | None] = mapped_column(
        ForeignKey("cabinet.id"), nullable=True
    )

    # Система управления: ручной ввод, NULL при автосоздании.
    control_system_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_control_system.id"), nullable=True
    )

    # Аудит последнего изменения.
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_by: Mapped[str] = mapped_column(String(100), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )