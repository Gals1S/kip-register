"""Шкаф (проектная сущность), см. REG-ARCH-db.md, раздел 6.3.

Шкаф — экземпляр типа в Библиотеке (§3.4 модели Core).
Фактическое значение характеристики шкафа: переопределение на экземпляре,
если задано; иначе наследование из типа, если тип назначен и значение в типе
задано; иначе не заполнено. Паттерн единый с прибором.
"""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class Cabinet(Base):
    """Шкаф проекта."""

    __tablename__ = "cabinet"
    __table_args__ = (
        UniqueConstraint("project_id", "designation", name="uq_cabinet_project_designation"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    designation: Mapped[str] = mapped_column(String(50), nullable=False)
    
    # Тип шкафа: nullable — черновик.
    cabinet_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_cabinet_type.id"), nullable=True
    )
    
    # Помещение: nullable — не назначено. FK NO ACTION: удаление помещения блокируется.
    room_id: Mapped[int | None] = mapped_column(
        ForeignKey("room.id", ondelete="NO ACTION"), nullable=True
    )
    
    # Характеристики: NULL — наследуется из типа (§4.2); если в типе не задано
    # или тип не назначен — не заполнено.
    control_system_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_control_system.id"), nullable=True
    )
    ip_rating_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ip_rating.id"), nullable=True
    )
    ex_marking_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref_ex_marking.id"), nullable=True
    )