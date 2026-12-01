"""Прибор (уровень 3), см. REG-ARCH-db.md, раздел 7.1 и 7.2.

Прибор ссылается на модель каталога; модель может быть не назначена
(черновик) — тогда ref_device_model_id = NULL.
Для наследуемых полей NULL означает «взять из модели», значение — переопределение.
Параметры процесса, диапазон и закупка — всегда уровня экземпляра, не наследуются.
"""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class Device(Base):
    """Прибор учёта."""

    __tablename__ = "device"
    __table_args__ = (
        UniqueConstraint("project_id", "tag", name="uq_device_project_tag"),
        CheckConstraint(
            "range_max IS NULL OR range_min IS NULL OR range_max >= range_min",
            name="range_max_ge_min",
        ),
        CheckConstraint(
            "process_range_max IS NULL OR process_range_min IS NULL OR process_range_max >= process_range_min",
            name="process_range_max_ge_min",
        ),
        CheckConstraint(
            "cable_entry_count IS NULL OR cable_entry_count > 0",
            name="cable_entry_count_positive",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    tag: Mapped[str] = mapped_column(String(50), nullable=False)
    ref_device_model_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_device_model.id"), nullable=True
    )

    # Характеристики: NULL — наследуется из модели; если в модели не задано — не заполнено.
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
        String(20), nullable=True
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

    # Параметры процесса: уровень экземпляра, вводит инженер.
    process_medium: Mapped[str | None] = mapped_column(String(50), nullable=True)
    design_pressure: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    design_pressure_unit_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_unit.id"), nullable=True
    )
    design_temperature: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    design_temperature_unit_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_unit.id"), nullable=True
    )
    operating_pressure: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    operating_pressure_unit_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_unit.id"), nullable=True
    )
    operating_temperature: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    operating_temperature_unit_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_unit.id"), nullable=True
    )
    process_range_min: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    process_range_max: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    process_range_unit_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_unit.id"), nullable=True
    )

    # Закупка.
    purchase_status_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_purchase_status.id"), nullable=True
    )
    purchase_basis: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Размещение и монтаж.
    room_id: Mapped[int | None] = mapped_column(
        ForeignKey("room.id"), nullable=True
    )
    mounting_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_mounting_type.id"), nullable=True
    )
    mounting_drawing_ref: Mapped[str | None] = mapped_column(
        String(500), nullable=True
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


class DeviceDocument(Base):
    """Связь «прибор ↔ документ» (M:N по типам).

    Прибор может быть привязан к документам разных типов, 
    но не более одного документа каждого типа (§7.2 REG-ARCH-db.md).
    """

    __tablename__ = "device_document"
    __table_args__ = (
        PrimaryKeyConstraint("device_id", "document_id"),
        UniqueConstraint("device_id", "doc_type_id", name="uq_device_doc_type"),
        ForeignKeyConstraint(
            ["document_id", "doc_type_id"],
            ["document.id", "document.doc_type_id"],
            ondelete="CASCADE",
            onupdate="NO ACTION",
        ),
    )

    device_id: Mapped[int] = mapped_column(
        ForeignKey("device.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[int] = mapped_column(nullable=False)
    doc_type_id: Mapped[int] = mapped_column(nullable=False)