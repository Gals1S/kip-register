"""Связь (кабель) между двумя узлами, см. REG-ARCH-db.md, раздел 9.1 и 9.2.

Заводские параметры марки не дублируются — читаются из ref_cable_mark.
Адреса Связи — exclusive FK + CHECK.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class Segment(Base):
    """Физическая связь (кабель) между двумя узлами."""

    __tablename__ = "segment"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(address_a_device_id, address_a_junction_box_id, address_a_cabinet_id) = 1",
            name="address_a_exactly_one",
        ),
        CheckConstraint(
            "num_nonnulls(address_b_device_id, address_b_junction_box_id, address_b_cabinet_id) = 1",
            name="address_b_exactly_one",
        ),
        CheckConstraint(
            "NOT (address_a_device_id IS NOT NULL AND address_a_device_id = address_b_device_id)",
            name="address_a_ne_b_device",
        ),
        CheckConstraint(
            "NOT (address_a_junction_box_id IS NOT NULL AND address_a_junction_box_id = address_b_junction_box_id)",
            name="address_a_ne_b_junction_box",
        ),
        CheckConstraint(
            "NOT (address_a_cabinet_id IS NOT NULL AND address_a_cabinet_id = address_b_cabinet_id)",
            name="address_a_ne_b_cabinet",
        ),
        CheckConstraint(
            "NOT (address_a_cabinet_id IS NOT NULL AND address_b_cabinet_id IS NOT NULL)",
            name="no_cabinet_to_cabinet",
        ),
        CheckConstraint(
            "length IS NULL OR length >= 0",
            name="length_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    index: Mapped[str] = mapped_column(String(50), nullable=False)

    # Адрес A: ровно один из трёх. NO ACTION: удаление узла блокируется, пока связь не переназначена.
    address_a_device_id: Mapped[int | None] = mapped_column(
        ForeignKey("device.id", ondelete="NO ACTION"), nullable=True
    )
    address_a_junction_box_id: Mapped[int | None] = mapped_column(
        ForeignKey("junction_box.id", ondelete="NO ACTION"), nullable=True
    )
    address_a_cabinet_id: Mapped[int | None] = mapped_column(
        ForeignKey("cabinet.id", ondelete="NO ACTION"), nullable=True
    )

    # Адрес B: ровно один из трёх.
    address_b_device_id: Mapped[int | None] = mapped_column(
        ForeignKey("device.id", ondelete="NO ACTION"), nullable=True
    )
    address_b_junction_box_id: Mapped[int | None] = mapped_column(
        ForeignKey("junction_box.id", ondelete="NO ACTION"), nullable=True
    )
    address_b_cabinet_id: Mapped[int | None] = mapped_column(
        ForeignKey("cabinet.id", ondelete="NO ACTION"), nullable=True
    )

    # Физические атрибуты: марка кабеля (FK), длина.
    # Заводские параметры (жилы, сечение, экран, броня) берутся из ref_cable_mark.
    cable_mark_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_cable_mark.id"), nullable=True
    )
    length: Mapped[float | None] = mapped_column(Numeric, nullable=True)

    # Аудит последнего изменения.
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_by: Mapped[str] = mapped_column(String(100), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class SegmentSignal(Base):
    """Связь «сигнал ↔ Связь» — кэш результатов трассировки (§9.2)."""

    __tablename__ = "segment_signal"

    signal_id: Mapped[int] = mapped_column(
        ForeignKey("signal.id", ondelete="CASCADE"), primary_key=True
    )
    segment_id: Mapped[int] = mapped_column(
        ForeignKey("segment.id", ondelete="CASCADE"), primary_key=True
    )