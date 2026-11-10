"""Декларативная база SQLAlchemy и соглашения об именовании ограничений.

Соглашения об именовании задают явные имена для PK, FK, UNIQUE, CHECK
и индексов. Это снимает главную проблему Alembic autogenerate:
безымянные ограничения невидимы для сравнения схем.

Требование дисциплины: каждый CheckConstraint в моделях обязан иметь
явное имя (name=...), иначе соглашение "ck" не сможет построить имя.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Соглашения об именовании ограничений (см. REG-ADR-002, п. 2.6).
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Декларативная база с соглашениями об именовании."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)