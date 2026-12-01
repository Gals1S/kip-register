"""Шаблон сигналов модели прибора (Библиотека), см. REG-ARCH-db.md, раздел 5.1.

Библиотечный шаблон сигналов: жёсткий перечень сигналов, которые есть у модели прибора,
и реализация по умолчанию. Уставок в шаблоне нет — они индивидуальны для каждого прибора.
"""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class RefDeviceModelSignal(Base):
    """Шаблон сигнала модели прибора."""

    __tablename__ = "ref_device_model_signal"
    __table_args__ = (
        UniqueConstraint(
            "ref_device_model_id", "position", name="uq_model_signal_position"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ref_device_model_id: Mapped[int] = mapped_column(
        ForeignKey("ref_device_model.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[str] = mapped_column(String(20), nullable=False)
    electrical_implementation_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_electrical_implementation.id"), nullable=True
    )