"""Документ (проектная сущность), см. REG-ARCH-db.md, раздел 6.2.

Документ всегда относится к конкретному Проекту.
Уникальный индекс (id, doc_type_id) необходим для составного FK в device_document.
"""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from kip_register.db.base import Base


class Document(Base):
    """Документ проекта."""

    __tablename__ = "document"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "doc_type_id", "number", "revision",
            name="uq_document_project_type_number_revision"
        ),
        UniqueConstraint("id", "doc_type_id", name="uq_document_id_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    doc_type_id: Mapped[int] = mapped_column(
        ForeignKey("ref_document_type.id"), nullable=False
    )
    number: Mapped[str] = mapped_column(String(50), nullable=False)
    revision: Mapped[str] = mapped_column(String(10), nullable=False)
    name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)