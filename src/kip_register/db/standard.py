"""Проектный стандарт (уровень 2), см. REG-ARCH-db.md, раздел 4.

Стандарт для модели на проекте. Задаёт значения по умолчанию для
характеристик прибора и жёсткий состав сигналов. Переопределение —
на уровне 3 (прибор/сигнал).
"""

from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class ProjectStandard(Base):
    """Проектный стандарт для модели на проекте.

    Параметры процесса и диапазон измерений в стандарт не входят —
    по модели они уровня 3 и не наследуются.
    """

    __tablename__ = "project_standard"
    __table_args__ = (
        UniqueConstraint("device_model_id", "name", name="uq_standard_model_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    device_model_id: Mapped[int] = mapped_column(
        ForeignKey("ref_device_model.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    # Характеристики прибора: значения по умолчанию (уровень 2).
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


class ProjectStandardSignal(Base):
    """Состав сигналов стандарта и значения по умолчанию.

    Состав сигналов задаётся на уровне 2 и на уровне 3 не меняется.
    Другой состав — другая модель.
    """

    __tablename__ = "project_standard_signal"
    __table_args__ = (
        UniqueConstraint(
            "project_standard_id", "position", name="uq_standard_signal_position"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_standard_id: Mapped[int] = mapped_column(
        ForeignKey("project_standard.id"), nullable=False
    )
    position: Mapped[str] = mapped_column(String(20), nullable=False)
    electrical_implementation_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_electrical_implementation.id"), nullable=True
    )
    setpoint_level_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_setpoint_level.id"), nullable=True
    )
    setpoint_value: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)