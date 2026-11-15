"""Прибор (уровень 3), см. REG-ARCH-db.md, раздел 5.

Прибор ссылается на проектный стандарт; стандарт может быть не назначен
(черновик, CORE-ADR-014) — тогда project_standard_id = NULL и сигналы
не создаются. Для наследуемых полей NULL означает «взять из стандарта»,
значение — переопределение на уровне 3. Параметры процесса и диапазон
измерений — всегда уровня 3, не наследуются.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class Device(Base):
    """Прибор учёта."""

    __tablename__ = "device"
    __table_args__ = (
        CheckConstraint(
            "range_max IS NULL OR range_min IS NULL OR range_max >= range_min",
            name="range_max_ge_min",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tag: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    project_standard_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_standard.id"), nullable=True
    )

    # Характеристики: NULL — из стандарта, значение — переопределение.
    ip_rating_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ip_rating.id"), nullable=True
    )
    ex_marking_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ex_marking.id"), nullable=True
    )
    climate_rating_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_climate_rating.id"), nullable=True
    )
    wetted_material_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_wetted_material.id"), nullable=True
    )
    body_material_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_body_material.id"), nullable=True
    )
    process_connection_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_process_connection_type.id"), nullable=True
    )
    process_connection_size: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    cable_entry_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_cable_entry_type.id"), nullable=True
    )
    cable_entry_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Диапазон измерений: вводится вручную, не наследуется.
    range_min: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    range_max: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    range_unit_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_unit.id"), nullable=True
    )

    # Параметры процесса: уровень 3, вводит инженер.
    process_medium: Mapped[str | None] = mapped_column(String(200), nullable=True)
    design_pressure: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    design_temperature: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    operating_pressure: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    operating_temperature: Mapped[Decimal | None] = mapped_column(
        Numeric, nullable=True
    )
    process_range: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Статус закупки.
    purchase_status_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_purchase_status.id"), nullable=True
    )
    purchase_basis: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Монтажная группа.
    room_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_room.id"), nullable=True
    )
    mounting_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_mounting_type.id"), nullable=True
    )
    mounting_drawing_ref: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    # Аудит последнего изменения.
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_by: Mapped[str] = mapped_column(String(100), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DeviceDocument(Base):
    """Связь «прибор ↔ документ» (M:N, без ограничения количества)."""

    __tablename__ = "device_document"

    device_id: Mapped[int] = mapped_column(
        ForeignKey("device.id", ondelete="CASCADE"), primary_key=True
    )
    document_id: Mapped[int] = mapped_column(
        ForeignKey("ref_document.id", ondelete="CASCADE"), primary_key=True
    )