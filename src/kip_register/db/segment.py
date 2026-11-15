"""Физический сегмент и связь с сигналами.

См. REG-ARCH-db.md, раздел 8 и REG-ADR-002, пп. 2.2–2.4.
Адреса сегмента — exclusive FK + CHECK: заполнен ровно один из
трёх вариантов (прибор / клеммная коробка / шкаф) для каждого конца.
Занятость жил не хранится — вычисляется агрегатом по связанным
сигналам. Обратные жилы — атрибут сегмента (spare_cores).
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class Segment(Base):
    """Физический сегмент кабеля с ровно двумя адресами."""

    __tablename__ = "segment"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(address_a_device_id, address_a_junction_box_id, "
            "address_a_cabinet_id) = 1",
            name="address_a_exactly_one",
        ),
        CheckConstraint(
            "num_nonnulls(address_b_device_id, address_b_junction_box_id, "
            "address_b_cabinet_id) = 1",
            name="address_b_exactly_one",
        ),
        CheckConstraint(
            "NOT (address_a_device_id IS NOT NULL "
            "AND address_a_device_id = address_b_device_id)",
            name="address_a_ne_b_address_b_device",
        ),
        CheckConstraint(
            "NOT (address_a_junction_box_id IS NOT NULL "
            "AND address_a_junction_box_id = address_b_junction_box_id)",
            name="address_a_ne_b_junction_box",
        ),
        CheckConstraint(
            "NOT (address_a_cabinet_id IS NOT NULL "
            "AND address_a_cabinet_id = address_b_cabinet_id)",
            name="address_a_ne_b_cabinet",
        ),
        CheckConstraint(
            "core_count IS NULL OR core_count > 0",
            name="core_count_positive",
        ),
        CheckConstraint(
            "length IS NULL OR length >= 0",
            name="length_non_negative",
        ),
        CheckConstraint(
            "spare_cores IS NULL OR spare_cores >= 0",
            name="spare_cores_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    index: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    # Адрес A: ровно один из трёх.
    address_a_device_id: Mapped[int | None] = mapped_column(
        ForeignKey("device.id"), nullable=True
    )
    address_a_junction_box_id: Mapped[int | None] = mapped_column(
        ForeignKey("junction_box.id"), nullable=True
    )
    address_a_cabinet_id: Mapped[int | None] = mapped_column(
        ForeignKey("cabinet.id"), nullable=True
    )

    # Адрес B: ровно один из трёх.
    address_b_device_id: Mapped[int | None] = mapped_column(
        ForeignKey("device.id"), nullable=True
    )
    address_b_junction_box_id: Mapped[int | None] = mapped_column(
        ForeignKey("junction_box.id"), nullable=True
    )
    address_b_cabinet_id: Mapped[int | None] = mapped_column(
        ForeignKey("cabinet.id"), nullable=True
    )

    # Физические атрибуты.
    cable_mark: Mapped[str | None] = mapped_column(String(200), nullable=True)
    core_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    length: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    shield: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    armor: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    spare_cores: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Аудит последнего изменения.
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_by: Mapped[str] = mapped_column(String(100), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SegmentSignal(Base):
    """Связь «сигнал ↔ физический сегмент» (M:N)."""

    __tablename__ = "segment_signal"

    signal_id: Mapped[int] = mapped_column(
        ForeignKey("signal.id", ondelete="CASCADE"), primary_key=True
    )
    segment_id: Mapped[int] = mapped_column(
        ForeignKey("segment.id", ondelete="CASCADE"), primary_key=True
    )