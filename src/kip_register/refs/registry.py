"""Реестр справочников Register.

Единая конфигурация 20 справочников: модель, URL-имя, поля, уникальные
ограничения, FK-зависимости, sample для тестов. Сервис CRUD (service.py)
и тесты работают по этому реестру, не дублируя описания таблиц.

URL-имя — имя таблицы без префикса ref_, в kebab-case:
ref_device_type → device-type.
"""

from dataclasses import dataclass, field

from kip_register.db import refs

@dataclass(frozen=True)
class FieldSpec:
    """Описание поля справочника.

    kind: "str" | "int" | "float" | "bool" | "fk".
    ref: для kind="fk" — URL-имя справочника-цели.
    """

    name: str
    kind: str
    required: bool = True
    max_length: int | None = None
    ref: str | None = None

@dataclass(frozen=True)
class RefSpec:
    """Описание справочника."""

    url: str
    model: type
    fields: tuple[FieldSpec, ...]
    unique: tuple[tuple[str, ...], ...] = ()
    deps: tuple[str, ...] = ()
    sample: dict = field(default_factory=dict)

def _str(name: str, required: bool = True, max_length: int | None = None) -> FieldSpec:
    return FieldSpec(name=name, kind="str", required=required, max_length=max_length)

def _int(name: str, required: bool = True) -> FieldSpec:
    return FieldSpec(name=name, kind="int", required=required)

def _float(name: str, required: bool = True) -> FieldSpec:
    return FieldSpec(name=name, kind="float", required=required)

def _bool(name: str, required: bool = True) -> FieldSpec:
    return FieldSpec(name=name, kind="bool", required=required)

def _fk(name: str, ref: str, required: bool = True) -> FieldSpec:
    return FieldSpec(name=name, kind="fk", required=required, ref=ref)

# Маркер FK в sample: значение заменяется на id созданной зависимости.
FK_MARKER = "<ref:{url}>"

def fk_marker(url: str) -> str:
    """Маркер ссылки на запись справочника url для sample."""
    return FK_MARKER.format(url=url)

REFS: tuple[RefSpec, ...] = (
    RefSpec(
        url="device-type",
        model=refs.RefDeviceType,
        fields=(_str("name", max_length=200),),
        unique=(("name",),),
        sample={"name": "Датчик давления"},
    ),
    RefSpec(
        url="manufacturer",
        model=refs.RefManufacturer,
        fields=(_str("name", max_length=200),),
        unique=(("name",),),
        sample={"name": "Производитель A"},
    ),
    RefSpec(
        url="device-model",
        model=refs.RefDeviceModel,
        fields=(
            _str("name", max_length=200),
            _fk("device_type_id", "device-type"),
            _fk("manufacturer_id", "manufacturer"),
            _fk("ip_rating_id", "ip-rating", required=False),
            _fk("ex_marking_id", "ex-marking", required=False),
            _fk("climate_rating_id", "climate-rating", required=False),
            _fk("wetted_material_id", "wetted-material", required=False),
            _fk("body_material_id", "body-material", required=False),
            _fk("process_connection_type_id", "process-connection-type", required=False),
            _str("process_connection_size", required=False, max_length=20),
            _fk("cable_entry_type_id", "cable-entry-type", required=False),
            _int("cable_entry_count", required=False),
        ),
        unique=(("name", "manufacturer_id"),),
        deps=("device-type", "manufacturer"),
        sample={
            "name": "Модель X",
            "device_type_id": fk_marker("device-type"),
            "manufacturer_id": fk_marker("manufacturer"),
        },
    ),
    RefSpec(
        url="electrical-implementation",
        model=refs.RefElectricalImplementation,
        fields=(
            _str("name", max_length=200),
            _int("core_count"),
        ),
        sample={"name": "4-20 мА, 2 жилы", "core_count": 2},
    ),
    RefSpec(
        url="setpoint-level",
        model=refs.RefSetpointLevel,
        fields=(_str("code", max_length=10),),
        unique=(("code",),),
        sample={"code": "HH"},
    ),
    RefSpec(
        url="ip-rating",
        model=refs.RefIpRating,
        fields=(_str("code", max_length=20),),
        unique=(("code",),),
        sample={"code": "IP65"},
    ),
    RefSpec(
        url="ex-marking",
        model=refs.RefExMarking,
        fields=(_str("code", max_length=30),),
        unique=(("code",),),
        sample={"code": "Ex ia IIC T4"},
    ),
    RefSpec(
        url="climate-rating",
        model=refs.RefClimateRating,
        fields=(_str("code", max_length=10),),
        unique=(("code",),),
        sample={"code": "У2"},
    ),
    RefSpec(
        url="wetted-material",
        model=refs.RefWettedMaterial,
        fields=(_str("name", max_length=200),),
        unique=(("name",),),
        sample={"name": "Нержавеющая сталь 12Х18Н10Т"},
    ),
    RefSpec(
        url="body-material",
        model=refs.RefBodyMaterial,
        fields=(_str("name", max_length=200),),
        unique=(("name",),),
        sample={"name": "Алюминий"},
    ),
    RefSpec(
        url="process-connection-type",
        model=refs.RefProcessConnectionType,
        fields=(_str("name", max_length=200),),
        unique=(("name",),),
        sample={"name": "Фланец"},
    ),
    RefSpec(
        url="cable-entry-type",
        model=refs.RefCableEntryType,
        fields=(_str("name", max_length=200),),
        unique=(("name",),),
        sample={"name": "M20x1.5"},
    ),
    RefSpec(
        url="unit",
        model=refs.RefUnit,
        fields=(_str("name", max_length=50),),
        unique=(("name",),),
        sample={"name": "МПа"},
    ),
    RefSpec(
        url="purchase-status",
        model=refs.RefPurchaseStatus,
        fields=(_str("name", max_length=100),),
        unique=(("name",),),
        sample={"name": "Заказано"},
    ),
    RefSpec(
        url="control-system",
        model=refs.RefControlSystem,
        fields=(_str("name", max_length=100),),
        unique=(("name",),),
        sample={"name": "РСУ"},
    ),
    RefSpec(
        url="mounting-type",
        model=refs.RefMountingType,
        fields=(_str("name", max_length=200),),
        unique=(("name",),),
        sample={"name": "Кронштейн"},
    ),
    RefSpec(
        url="document-type",
        model=refs.RefDocumentType,
        fields=(_str("name", max_length=100),),
        unique=(("name",),),
        sample={"name": "Чертёж"},
    ),
    RefSpec(
        url="cable-mark",
        model=refs.RefCableMark,
        fields=(
            _str("name", max_length=200),
            _int("core_count"),
            _float("core_section"),
            _bool("shield"),
            _bool("armor"),
        ),
        unique=(("name",),),
        sample={
            "name": "КВВГ 4x1.5",
            "core_count": 4,
            "core_section": 1.5,
            "shield": True,
            "armor": False,
        },
    ),
    RefSpec(
        url="cabinet-type",
        model=refs.RefCabinetType,
        fields=(
            _str("name", max_length=200),
            _fk("default_control_system_id", "control-system", required=False),
            _fk("default_ip_rating_id", "ip-rating", required=False),
            _fk("default_ex_marking_id", "ex-marking", required=False),
        ),
        unique=(("name",),),
        sample={"name": "Шкаф управления тип 1"},
    ),
    RefSpec(
        url="junction-box-type",
        model=refs.RefJunctionBoxType,
        fields=(
            _str("name", max_length=200),
            _fk("default_ip_rating_id", "ip-rating", required=False),
            _fk("default_ex_marking_id", "ex-marking", required=False),
        ),
        unique=(("name",),),
        sample={"name": "Коробка соединительная тип 1"},
    ),
)

REFS_BY_URL: dict[str, RefSpec] = {spec.url: spec for spec in REFS}