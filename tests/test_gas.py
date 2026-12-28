"""Gasflaschen, Wechsel der Art und erhaltene Zwischenpunkte. Alles erfunden."""

import json
from contextlib import contextmanager
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.supersense import const

from .conftest import MAC
from .test_calibration import app_entry
from .test_config_flow import FLOW, INFO, options, submit
from .test_integration import state

# Ein eigener Abgleich: leer 300, voll 1200. Rohwert 750 ist dann die Hälfte.
OWN = [[0, 300], [1000, 1200]]


@pytest.fixture(autouse=True)
def half_full(sensor):
    sensor.notify = bytes.fromhex("0750999999999999")


def entity_id(hass, key):
    return er.async_get(hass).async_get_entity_id("sensor", const.DOMAIN, f"{MAC}_{key}")


def values(hass, key="gas_kg"):
    """(Menge, Prozent) wie angezeigt."""
    return state(hass, key), state(hass, "fill_level_percent")


async def setup(hass, **opts):
    """Ein Eintrag wie aus 2.0.0b1, mit den angegebenen Optionen."""
    entry = MockConfigEntry(
        domain=const.DOMAIN,
        version=2,
        title="Flasche",
        unique_id=MAC,
        data={"mac": MAC, "name": "SSBT1A2B"},
        options=opts,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


async def restart(hass, entry):
    """Wie ein Neustart: entladen, Gespeichertes durch JSON, neu laden."""
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(
        entry, options=json.loads(json.dumps(dict(entry.options)))
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED


async def set_kind(hass, entry, kind):
    result = await submit(hass, await options(hass, entry, "type"), {"kind": kind})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def calibrate(hass, entry, sensor, kg, raw):
    sensor.notify = bytes.fromhex(f"{raw:04d}999999999999")
    result = await options(hass, entry, "calibrate_gas")
    result = await submit(hass, result, {"litres": kg})
    if result["type"] is FlowResultType.SHOW_PROGRESS:
        result = await hass.config_entries.options.async_configure(result["flow_id"])
        await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    sensor.notify = bytes.fromhex("0750999999999999")
    await entry.runtime_data.async_refresh()


async def import_file(hass, entry, tmp_path, step="import_file_gas", **changes):
    path = tmp_path / "x.cwsettings"
    path.write_text(json.dumps({"configurations": [app_entry(**changes)]}))

    @contextmanager
    def upload(_hass, _file_id):
        yield path

    with patch(f"{FLOW}.process_uploaded_file", upload):
        return await submit(hass, await options(hass, entry, step), {"file": "0" * 32})


async def test_new_gas_cylinder(hass, sensor):
    with patch(f"{FLOW}.bluetooth.async_discovered_service_info", return_value=[INFO]):
        result = await hass.config_entries.flow.async_init(
            const.DOMAIN, context={"source": SOURCE_USER}
        )
        configure = hass.config_entries.flow.async_configure
        result = await configure(result["flow_id"], {"mac": MAC})
        result = await configure(result["flow_id"], {"name": "Gas", "kind": "gas"})
    assert result["step_id"] == "size_gas"
    assert result["data_schema"]({}) == {"tank_capacity": 11}
    result = await configure(result["flow_id"], {"tank_capacity": 11})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["options"] == {"kind": "gas", "tank_capacity": 11}

    # Ohne Abgleich: keine Menge, keine Prozent, aber der Rohwert.
    assert values(hass) == ("unknown", "unknown")
    assert state(hass, "fill_level_raw") == "750"
    assert entity_id(hass, "fill_level_liter") is None
    attributes = hass.states.get(entity_id(hass, "gas_kg")).attributes
    assert attributes["unit_of_measurement"] == "kg"
    assert attributes["device_class"] == "weight"
    assert attributes["icon"] == "mdi:propane-tank"
    await restart(hass, result["result"])
    assert values(hass) == ("unknown", "unknown")


async def test_tank_to_gas_with_own_calibration(hass, sensor):
    entry = await setup(hass, tank_capacity=11, calibration=OWN)
    assert values(hass, "fill_level_liter") == ("5.5", "50.0")
    registry = er.async_get(hass)
    raw = entity_id(hass, "fill_level_raw")
    assert registry.async_get(raw).disabled_by is er.RegistryEntryDisabler.INTEGRATION

    await set_kind(hass, entry, "gas")
    assert entry.options["calibration"] == OWN and entry.options["tank_capacity"] == 11
    assert values(hass) == ("5.5", "50.0")  # sofort, ohne neuen Abgleich
    assert entity_id(hass, "fill_level_liter") is None
    assert registry.async_get(raw).disabled_by is None
    await restart(hass, entry)
    assert values(hass) == ("5.5", "50.0")

    await set_kind(hass, entry, "tank")
    assert entity_id(hass, "gas_kg") is None
    assert values(hass, "fill_level_liter") == ("5.5", "50.0")
    await restart(hass, entry)
    assert values(hass, "fill_level_liter") == ("5.5", "50.0")


async def test_raw_value_disabled_by_the_user_stays_off(hass, sensor):
    entry = await setup(hass, tank_capacity=11)
    registry = er.async_get(hass)
    raw = entity_id(hass, "fill_level_raw")
    registry.async_update_entity(raw, disabled_by=er.RegistryEntryDisabler.USER)
    await set_kind(hass, entry, "gas")
    assert registry.async_get(raw).disabled_by is er.RegistryEntryDisabler.USER


async def test_carried_over_default_is_no_calibration(hass, sensor):
    """Nur leer selbst abgeglichen, "voll" ist noch die Tankvorgabe."""
    entry = await setup(hass, tank_capacity=11, calibration=[[0, 300], [1000, 2475]])
    await set_kind(hass, entry, "gas")
    assert values(hass) == ("unknown", "unknown")
    assert entry.options["calibration"] == [[0, 300], [1000, 2475]]  # nichts gelöscht
    await restart(hass, entry)
    assert values(hass) == ("unknown", "unknown")
    await calibrate(hass, entry, sensor, 11, 1200)
    assert values(hass) == ("5.5", "50.0")
    await restart(hass, entry)
    assert values(hass) == ("5.5", "50.0")


async def test_tank_defaults_alone_show_nothing(hass, sensor):
    entry = await setup(hass, tank_capacity=11, calibration=[[0, 0], [1000, 2475]])
    await set_kind(hass, entry, "gas")
    assert values(hass) == ("unknown", "unknown")


async def test_two_steps_and_back_with_one_point(hass, sensor):
    entry = await setup(hass, kind="gas", tank_capacity=11)
    await calibrate(hass, entry, sensor, 0, 300)
    assert entry.options["calibration"] == [[0, 300]]
    assert values(hass) == ("unknown", "unknown")
    await restart(hass, entry)
    assert values(hass) == ("unknown", "unknown")

    # Zurück zum Tank: für "voll" gilt die Tankvorgabe 2475.
    await set_kind(hass, entry, "tank")
    assert values(hass, "fill_level_liter") == ("2.3", "20.7")
    await restart(hass, entry)
    assert values(hass, "fill_level_liter") == ("2.3", "20.7")

    await set_kind(hass, entry, "gas")
    assert values(hass) == ("unknown", "unknown")
    await calibrate(hass, entry, sensor, 11, 1200)
    assert values(hass) == ("5.5", "50.0")
    await restart(hass, entry)
    assert values(hass) == ("5.5", "50.0")


async def test_tank_with_a_point_the_default_does_not_fit(hass, sensor):
    entry = await setup(hass, kind="gas", tank_capacity=11, calibration=[[0, 3000]])
    await set_kind(hass, entry, "tank")
    assert values(hass, "fill_level_liter") == ("unknown", "unknown")
    await restart(hass, entry)
    assert values(hass, "fill_level_liter") == ("unknown", "unknown")


@pytest.mark.parametrize("way", ["calibrate", "points", "file"])
async def test_own_gas_points_count_even_if_they_look_like_defaults(
    hass, sensor, tmp_path, way
):
    entry = await setup(hass, kind="gas", tank_capacity=11)
    if way == "calibrate":
        await calibrate(hass, entry, sensor, 0, 0)
        await calibrate(hass, entry, sensor, 11, 2475)
    elif way == "points":
        await submit(hass, await options(hass, entry, "points"), {"p0": 0, "p100": 2475})
    else:
        await import_file(
            hass, entry, tmp_path, capacity_unit="kg", capacity_value=11,
            calibrated_levels={"0": 0, "100": 2475},
        )
    expected = ("3.3", "30.3")  # 750 von 2475
    assert values(hass) == expected
    await restart(hass, entry)
    assert values(hass) == expected
    # Auch über Tank und zurück bleibt es ein eigener Abgleich.
    await set_kind(hass, entry, "tank")
    await set_kind(hass, entry, "gas")
    assert values(hass) == expected


async def test_capacity_with_a_decimal(hass, sensor):
    entry = await setup(hass, kind="gas", tank_capacity=11, calibration=OWN)
    result = await options(hass, entry, "general_gas")
    await submit(hass, result, {"tank_capacity": 2.75, "interval": 15})
    assert entry.options["tank_capacity"] == 2.8
    assert state(hass, "gas_kg") == "1.4"
    await set_kind(hass, entry, "tank")
    assert entry.options["tank_capacity"] == 3


async def test_units_of_the_app_file(hass, sensor, tmp_path):
    entry = await setup(hass, kind="gas", tank_capacity=11)
    result = await import_file(hass, entry, tmp_path, capacity_unit="liters")
    assert result["errors"] == {"base": "file_unit_gas"}
    for unit in ("kg", "Kilograms"):
        result = await import_file(
            hass, entry, tmp_path, capacity_unit=unit, capacity_value=2.75,
            calibrated_levels=None,
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options["tank_capacity"] == 2.8
    await set_kind(hass, entry, "tank")
    result = await import_file(hass, entry, tmp_path, "import_file", capacity_unit="kg")
    assert result["errors"] == {"base": "file_unit"}


BETWEEN = [[0, 0], [500, 1802], [1000, 2475]]


async def test_points_in_between_are_kept(hass, sensor):
    entry = await setup(hass, tank_capacity=100, calibration=BETWEEN)
    result = await options(hass, entry, "points")
    assert result["step_id"] == "points_between"
    assert result["description_placeholders"] == {"points": "50 % → 1802"}
    # Unverändert speichern: nichts geht verloren.
    result = await submit(hass, result, {"p0": 0, "p100": 2475, "keep": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["calibration"] == BETWEEN

    # Passt nicht: Fehler, nichts geändert.
    result = await options(hass, entry, "points")
    result = await submit(hass, result, {"p0": 0, "p100": 1700, "keep": True})
    assert result["errors"] == {"base": "points_between"}
    every = {f"p{step}": step * 20 for step in (0, 20, 40, 60, 80)} | {"p100": 2475}
    result = await submit(hass, result, every | {"keep": True})
    assert result["errors"] == {"base": "points_too_many"}
    assert entry.options["calibration"] == BETWEEN

    # Ausdrücklich verwerfen geht.
    result = await submit(hass, result, {"p0": 0, "p100": 2475, "keep": False})
    assert entry.options["calibration"] == [[0, 0], [1000, 2475]]
    assert (await options(hass, entry, "points"))["step_id"] == "points"


async def test_update_from_2_0_0b1(hass, sensor):
    """Eintrag ohne Art, Entitäten schon angelegt: alles bleibt."""
    registry = er.async_get(hass)
    entry = MockConfigEntry(
        domain=const.DOMAIN,
        version=2,
        title="Wasser",
        unique_id=MAC,
        data={"mac": MAC, "name": "SSBT1A2B"},
        options={"tank_capacity": 100, "calibration": BETWEEN},
    )
    entry.add_to_hass(hass)
    old = {
        key: registry.async_get_or_create(
            "sensor", const.DOMAIN, f"{MAC}_{key}", config_entry=entry
        ).entity_id
        for key in ("fill_level_liter", "fill_level_percent", "fill_level_raw")
    }
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert {key: entity_id(hass, key) for key in old} == old
    assert entity_id(hass, "gas_kg") is None
    assert entry.options == {"tank_capacity": 100, "calibration": BETWEEN}
    assert state(hass, "fill_level_liter") == "20.8"  # 750 zwischen 0 und 1802
