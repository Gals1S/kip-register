"""Помещение (проектная сущность), см. REG-ARCH-db.md, раздел 6.1.

Помещение уникально для объекта проекта, аналогов в Библиотеке не имеет.
Требования к среде используются диагностикой (1) — сравнение фактических
характеристик узла с требованиями помещения.
"""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class Room(Base):
    """Помещение проекта."""

    __tablename__ = "room"
    __table_args__ = (
        UniqueConstraint("project_id", "number", name="uq_room_project_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    number: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    deck: Mapped[str | None] = mapped_column(String(100), nullable=True)
    construction_area: Mapped[str | None] = mapped_column(String(100), nullable=True)
    
    # Требования к среде (§6.1): все nullable — NULL = требование не задано.
    required_ip_rating_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ip_rating.id"), nullable=True
    )
    required_ex_marking_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ex_marking.id"), nullable=True
    )
    required_climate_rating_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_climate_rating.id"), nullable=True
    )