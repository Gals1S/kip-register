"""Слой доступа к базе данных Register."""

from kip_register.db.project import Project
from kip_register.db.model_signal import RefDeviceModelSignal
from kip_register.db.room import Room
from kip_register.db.document import Document
from kip_register.db.cabinet import Cabinet
from kip_register.db.junction_box import JunctionBox

__all__ = [
    "Project",
    "RefDeviceModelSignal",
    "Room",
    "Document",
    "Cabinet",
    "JunctionBox",
]