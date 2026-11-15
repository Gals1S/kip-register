"""cascade FKs for dependent tables

Revision ID: a1c2e3f4b5d6
Revises: 77df9a477560
Create Date: 2026-11-15 19:00:00.000000

CORE-TASK-006: ON DELETE CASCADE для зависимых таблиц — signal,
signal_override_history, segment_signal, device_override_history,
device_document. Адреса сегмента (segment.address_a/b_*) остаются
NO ACTION (RESTRICT-поведение) — сегмент самостоятельный физический
объект.

Autogenerate не видит ondelete в существующих FK — миграция написана
вручную (REG-ADR-002, п. 2.6).
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a1c2e3f4b5d6'
down_revision: Union[str, Sequence[str], None] = '77df9a477560'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (table, constraint, column, referred_table, referred_column)
CASCADE_FKS = [
    ("signal", "fk_signal_device_id_device", "device_id", "device", "id"),
    (
        "signal_override_history",
        "fk_signal_override_history_signal_id_signal",
        "signal_id",
        "signal",
        "id",
    ),
    (
        "segment_signal",
        "fk_segment_signal_signal_id_signal",
        "signal_id",
        "signal",
        "id",
    ),
    (
        "segment_signal",
        "fk_segment_signal_segment_id_segment",
        "segment_id",
        "segment",
        "id",
    ),
    (
        "device_override_history",
        "fk_device_override_history_device_id_device",
        "device_id",
        "device",
        "id",
    ),
    (
        "device_document",
        "fk_device_document_device_id_device",
        "device_id",
        "device",
        "id",
    ),
    (
        "device_document",
        "fk_device_document_document_id_ref_document",
        "document_id",
        "ref_document",
        "id",
    ),
]


def upgrade() -> None:
    """Upgrade schema: заменить FK на ON DELETE CASCADE."""
    for table, name, column, ref_table, ref_column in CASCADE_FKS:
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(
            name,
            table,
            ref_table,
            [column],
            [ref_column],
            ondelete="CASCADE",
        )


def downgrade() -> None:
    """Downgrade schema: вернуть NO ACTION (RESTRICT-поведение)."""
    for table, name, column, ref_table, ref_column in CASCADE_FKS:
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(
            name,
            table,
            ref_table,
            [column],
            [ref_column],
        )