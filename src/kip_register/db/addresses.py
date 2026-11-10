"""Адреса сегмента: клеммные коробки и шкафы/панели.

См. REG-ARCH-db.md, раздел 7. Модель Core называет их адресами
сегмента и не детализирует состав полей. Здесь — минимальный набор:
идентификатор и обозначение, уникальное в проекте. Прибор как адрес
сегмента — это таблица device (отдельной таблицы не требуется).
"""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class JunctionBox(Base):
    """Клеммная коробка — адрес сегмента."""

    __tablename__ = "junction_box"

    id: Mapped[int] = mapped_column(primary_key=True)
    designation: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True
    )


class Cabinet(Base):
    """Шкаф/панель — адрес сегмента."""

    __tablename__ = "cabinet"

    id: Mapped[int] = mapped_column(primary_key=True)
    designation: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True
    )