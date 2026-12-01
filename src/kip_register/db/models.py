"""Сборка всех моделей Register в одном месте.

Импортирует модели из всех файлов, чтобы Alembic видел полный набор
таблиц, а проверка слоя БД выполнялась одной командой:

    python -c "import kip_register.db.models; print('все модели ok')"

Порядок импорта — от справочников к зависимым таблицам.

Здесь же централизованно создаются индексы на внешних ключах
(REG-ARCH-db.md, раздел 11: «все внешние ключи индексируются»).
Ведущая колонка первичного ключа пропускается — её покрывает PK-индекс;
хвостовая колонка составного PK индексируется (обратный поиск).
"""

from sqlalchemy import Index

from kip_register.db import refs  # noqa: F401 — справочники (Библиотека)
from kip_register.db import project  # noqa: F401 — проект
from kip_register.db import model_signal  # noqa: F401 — шаблон сигналов модели
from kip_register.db import room  # noqa: F401 — помещение (проект)
from kip_register.db import document  # noqa: F401 — документ (проект)
from kip_register.db import cabinet  # noqa: F401 — шкаф (проект)
from kip_register.db import junction_box  # noqa: F401 — коробка (проект)
from kip_register.db import device  # noqa: F401 — прибор (проект)
from kip_register.db import signal  # noqa: F401 — сигнал (проект)
from kip_register.db import segment  # noqa: F401 — связь и M:N (проект)
from kip_register.db import audit  # noqa: F401 — история переопределений

from kip_register.db.base import Base  # noqa: F401 — для Alembic

def _create_fk_indexes() -> None:
    """Создаёт индекс на каждой FK-колонке, если его ещё нет."""
    for table in Base.metadata.tables.values():
        pk_cols = list(table.primary_key.columns)
        existing = {idx.name for idx in table.indexes}
        for col in table.columns:
            if not col.foreign_keys:
                continue
            # Ведущая колонка PK уже покрыта PK-индексом.
            if pk_cols and col.name == pk_cols[0].name:
                continue
            name = f"ix_{table.name}_{col.name}"
            if name in existing:
                continue
            Index(name, col)
            existing.add(name)

_create_fk_indexes()

__all__ = ["Base"]