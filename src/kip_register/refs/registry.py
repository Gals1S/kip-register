"""Реестр справочников Register.

Единая конфигурация 18 справочников: модель, URL-имя, поля, уникальные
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

    kind: "str" | "int" | "fk".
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
        fields=(_str("code", max_length=100),),
        unique=(("code",),),
        sample={"code": "Ex ia IIC T4"},
    ),
    RefSpec(
        url="climate-rating",
        model=refs.RefClimateRating,
        fields=(_str("code", max_length=50),),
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
        url="document",
        model=refs.RefDocument,
        fields=(
            _str("doc_type", max_length=100),
            _str("number", max_length=100),
            _str("revision", max_length=50),
            _str("name", max_length=500),
        ),
        unique=(("doc_type", "number", "revision"),),
        sample={
            "doc_type": "Чертёж",
            "number": "АБВГ.123456.001",
            "revision": "0",
            "name": "Монтажный чертёж",
        },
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
        url="room",
        model=refs.RefRoom,
        fields=(
            _str("number", max_length=100),
            _str("name", max_length=200),
            _str("deck", required=False, max_length=100),
            _str("construction_area", required=False, max_length=100),
        ),
        unique=(("number",),),
        sample={
            "number": "101",
            "name": "Аппаратная",
            "deck": "Палуба 2",
            "construction_area": "Район 1",
        },
    ),
    RefSpec(
        url="mounting-type",
        model=refs.RefMountingType,
        fields=(_str("name", max_length=200),),
        unique=(("name",),),
        sample={"name": "Кронштейн"},
    ),
)


REFS_BY_URL: dict[str, RefSpec] = {spec.url: spec for spec in REFS}