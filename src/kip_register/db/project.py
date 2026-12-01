"""Проект, см. REG-ARCH-db.md, раздел 3.1."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class Project(Base):
    """Проект.

    Удаление проекта каскадно удаляет все проектные данные проекта.
    """

    __tablename__ = "project"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    tag_prefix: Mapped[str | None] = mapped_column(String(50), nullable=True)