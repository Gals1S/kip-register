"""Коробка (проектная сущность), см. REG-ARCH-db.md, раздел 6.4.

Коробка — экземпляр типа в Библиотеке (§3.5 модели Core).
Фактическое значение характеристики коробки: переопределение на экземпляре,
если задано; иначе наследование из типа, если тип назначен и значение в типе
задано; иначе не заполнено. Паттерн единый с прибором и шкафом.
"""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class JunctionBox(Base):
    """Коробка проекта."""

    __tablename__ = "junction_box"
    __table_args__ = (
        UniqueConstraint("project_id", "designation", name="uq_junction_box_project_designation"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    designation: Mapped[str] = mapped_column(String(50), nullable=False)
    
    # Тип коробки: nullable — черновик.
    junction_box_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_junction_box_type.id"), nullable=True
    )
    
    # Помещение: nullable — не назначено. FK NO ACTION: удаление помещения блокируется.
    room_id: Mapped[int | None] = mapped_column(
        ForeignKey("room.id", ondelete="NO ACTION"), nullable=True
    )
    
    # Характеристики: NULL — наследуется из типа (§4.2); если в типе не задано
    # или тип не назначен — не заполнено.
    ip_rating_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ip_rating.id"), nullable=True
    )
    ex_marking_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ex_marking.id"), nullable=True
    )