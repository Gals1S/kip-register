"""Справочники Register (18 таблиц, см. REG-ARCH-db.md, раздел 3).

Справочники — отдельный ссылочный слой. Модель проекта ссылается
на них, не копируя. Стандартизованные коды — в справочниках;
вариативные значения — свободный ввод или «справочник + уточнение».

Все справочники наследуют AuditMixin (CORE-ADR-013): поля аудита
последнего изменения, полная история для справочников не ведётся.
"""

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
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
    """Модели приборов: название, тип, производитель."""

    __tablename__ = "ref_device_model"
    __table_args__ = (
        UniqueConstraint("name", "manufacturer_id", name="uq_model_name_manufacturer"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    device_type_id: Mapped[int] = mapped_column(
        ForeignKey("ref_device_type.id"), nullable=False
    )
    manufacturer_id: Mapped[int] = mapped_column(
        ForeignKey("ref_manufacturer.id"), nullable=False
    )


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
    name: Mapped[str] = mapped_column(String(200), nullable=False)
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
    code: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)


class RefClimateRating(Base, AuditMixin):
    """Климатические исполнения."""

    __tablename__ = "ref_climate_rating"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)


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


class RefDocument(Base, AuditMixin):
    """Документы проекта: тип, номер, ревизия, наименование."""

    __tablename__ = "ref_document"
    __table_args__ = (
        UniqueConstraint(
            "doc_type", "number", "revision", name="uq_document_type_number_revision"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    doc_type: Mapped[str] = mapped_column(String(100), nullable=False)
    number: Mapped[str] = mapped_column(String(100), nullable=False)
    revision: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(500), nullable=False)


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


class RefRoom(Base, AuditMixin):
    """Помещения: номер, наименование, палуба, строительный район.

    Палуба и строительный район — атрибуты помещения. Вводятся один
    раз при создании записи помещения; отдельно не вводятся.
    """

    __tablename__ = "ref_room"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    deck: Mapped[str | None] = mapped_column(String(100), nullable=True)
    construction_area: Mapped[str | None] = mapped_column(String(100), nullable=True)


class RefMountingType(Base, AuditMixin):
    """Типы монтажа (фланец, кронштейн, стойка, трубопровод, стена, встроенный).

    Состав — данные проекта, не контракт; пополняется ответственным
    за проект.
    """

    __tablename__ = "ref_mounting_type"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)