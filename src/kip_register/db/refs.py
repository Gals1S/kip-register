"""Справочники Register (Библиотека), см. REG-ARCH-db.md, раздел 4.

Справочники — отдельный ссылочный слой. Модель проекта ссылается
на них, не копируя. Стандартизованные коды — в справочниках;
вариативные значения — свободный ввод или «справочник + уточнение».

Все справочники наследуют AuditMixin (CORE-ADR-013): поля аудита
последнего изменения, полная история для справочников не ведётся.
"""

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base
from kip_register.db.mixins import AuditMixin


class RefDeviceType(Base, AuditMixin):
    """Типы приборов."""

    __tablename__ = "ref_device_type"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)


class RefManufacturer(Base, AuditMixin):
    """Производители."""

    __tablename__ = "ref_manufacturer"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)


class RefDeviceModel(Base, AuditMixin):
    """Модели приборов: название, тип, производитель, заводские характеристики (§4.1)."""

    __tablename__ = "ref_device_model"
    __table_args__ = (
        UniqueConstraint("name", "manufacturer_id", name="uq_model_name_manufacturer"),
        CheckConstraint(
            "cable_entry_count IS NULL OR cable_entry_count > 0",
            name="cable_entry_count_positive",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    device_type_id: Mapped[int] = mapped_column(
        ForeignKey("ref_device_type.id"), nullable=False
    )
    manufacturer_id: Mapped[int] = mapped_column(
        ForeignKey("ref_manufacturer.id"), nullable=False
    )

    # Заводские характеристики (§4.1): все nullable — NULL = не указано в каталоге.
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


class RefElectricalImplementation(Base, AuditMixin):
    """Электрические реализации сигналов.

    У каждой записи — ровно одно число жил. Варианты (RTD 3/4 провода)
    — отдельные записи.
    """

    __tablename__ = "ref_electrical_implementation"
    __table_args__ = (
        CheckConstraint("core_count > 0", name="core_count_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    core_count: Mapped[int] = mapped_column(Integer, nullable=False)


class RefSetpointLevel(Base, AuditMixin):
    """Уровни уставок: HHH, HH, H, L, LL, LLL."""

    __tablename__ = "ref_setpoint_level"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)


class RefIpRating(Base, AuditMixin):
    """Степени защиты IP."""

    __tablename__ = "ref_ip_rating"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)


class RefExMarking(Base, AuditMixin):
    """Маркировки Ex."""

    __tablename__ = "ref_ex_marking"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)


class RefClimateRating(Base, AuditMixin):
    """Климатические исполнения."""

    __tablename__ = "ref_climate_rating"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)


class RefWettedMaterial(Base, AuditMixin):
    """Материалы, контактирующие со средой."""

    __tablename__ = "ref_wetted_material"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)


class RefBodyMaterial(Base, AuditMixin):
    """Материалы корпуса."""

    __tablename__ = "ref_body_material"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)


class RefProcessConnectionType(Base, AuditMixin):
    """Типы присоединения к процессу."""

    __tablename__ = "ref_process_connection_type"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)


class RefCableEntryType(Base, AuditMixin):
    """Типы кабельных вводов."""

    __tablename__ = "ref_cable_entry_type"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)


class RefUnit(Base, AuditMixin):
    """Единицы измерения."""

    __tablename__ = "ref_unit"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)


class RefPurchaseStatus(Base, AuditMixin):
    """Статусы закупки."""

    __tablename__ = "ref_purchase_status"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)


class RefControlSystem(Base, AuditMixin):
    """Системы управления: РСУ, ПАЗ, ПЛК."""

    __tablename__ = "ref_control_system"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)


class RefMountingType(Base, AuditMixin):
    """Типы монтажа (фланец, кронштейн, стойка, трубопровод, стена, встроенный)."""

    __tablename__ = "ref_mounting_type"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)


class RefDocumentType(Base, AuditMixin):
    """Типы документов: Схема соединений, Опросный лист и т.п. (§7.8)."""

    __tablename__ = "ref_document_type"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)


class RefCableMark(Base, AuditMixin):
    """Марки кабелей с заводскими характеристиками (§4, §7.9)."""

    __tablename__ = "ref_cable_mark"
    __table_args__ = (
        CheckConstraint("core_count > 0", name="cable_core_count_positive"),
        CheckConstraint("core_section > 0", name="cable_core_section_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    core_count: Mapped[int] = mapped_column(Integer, nullable=False)
    core_section: Mapped[float] = mapped_column(nullable=False)
    shield: Mapped[bool] = mapped_column(Boolean, nullable=False)
    armor: Mapped[bool] = mapped_column(Boolean, nullable=False)


class RefCabinetType(Base, AuditMixin):
    """Типы шкафов с заводскими значениями по умолчанию (§4.2)."""

    __tablename__ = "ref_cabinet_type"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    
    # Заводские значения по умолчанию (§4.2): все nullable.
    default_control_system_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_control_system.id"), nullable=True
    )
    default_ip_rating_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ip_rating.id"), nullable=True
    )
    default_ex_marking_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ex_marking.id"), nullable=True
    )


class RefJunctionBoxType(Base, AuditMixin):
    """Типы коробок с заводскими значениями по умолчанию (§4.2)."""

    __tablename__ = "ref_junction_box_type"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    
    # Заводские значения по умолчанию (§4.2): все nullable.
    default_ip_rating_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ip_rating.id"), nullable=True
    )
    default_ex_marking_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ex_marking.id"), nullable=True
    )