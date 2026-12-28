"""Einrichtung und Einstellungen."""

import json
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_BLUETOOTH, SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType, InvalidData

from custom_components.supersense import const

from .conftest import MAC
from .test_calibration import app_entry
from .test_integration import state

FLOW = "custom_components.supersense.config_flow"
INFO = SimpleNamespace(address=MAC, name="SSBT1A2B", service_uuids=[])


@pytest.fixture
def heard():
    with patch(f"{FLOW}.bluetooth.async_discovered_service_info") as infos:
        infos.return_value = [
            INFO,
            SimpleNamespace(address="02:00:00:00:00:01", name="Radio", service_uuids=[]),
        ]
        yield infos


async def finish(hass, result):
    assert result["step_id"] == "setup"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Wasser", "kind": "tank"}
    )
    assert result["step_id"] == "size"
    assert result["data_schema"]({}) == {"tank_capacity": 100}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"tank_capacity": 90}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {"kind": "tank", "tank_capacity": 90}
    return result["data"]


async def test_user(hass, sensor, heard):
    start = lambda: hass.config_entries.flow.async_init(  # noqa: E731
        const.DOMAIN, context={"source": SOURCE_USER}
    )
    result = await start()
    assert list(result["data_schema"].schema["mac"].container) == [MAC]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"mac": MAC})
    assert await finish(hass, result) == {"mac": MAC, "name": "SSBT1A2B"}

    # Schon eingerichtet: nicht mehr in der Liste, von Hand abgewiesen.
    result = await start()
    assert result["step_id"] == "manual"
    configure = hass.config_entries.flow.async_configure
    result = await configure(result["flow_id"], {"mac": "Unsinn"})
    assert result["errors"] == {"mac": "invalid_mac"}
    result = await configure(result["flow_id"], {"mac": MAC.lower()})
    assert result["reason"] == "already_configured"


async def test_discovered(hass, sensor):
    result = await hass.config_entries.flow.async_init(
        const.DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=INFO
    )
    assert await finish(hass, result) == {"mac": MAC, "name": "SSBT1A2B"}


async def options(hass, entry, step):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def submit(hass, result, data):
    result = await hass.config_entries.options.async_configure(result["flow_id"], data)
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def test_general(hass, sensor, entry):
    result = await options(hass, entry, "general")
    await submit(hass, result, {"tank_capacity": 50, "interval": 15})
    assert state(hass, "fill_level_liter") == "36.4"
    assert sensor.connects == 1  # umgerechnet, nicht neu verbunden


async def test_points(hass, sensor, entry):
    result = await options(hass, entry, "points")
    result = await submit(hass, result, {"p0": 100})
    assert result["errors"] == {"base": "points_ends"}
    result = await submit(hass, result, {"p0": 0, "p40": 1802, "p100": 2475})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["calibration"] == [[0, 0], [400, 1802], [1000, 2475]]
    assert state(hass, "fill_level_percent") == "40.0"


async def test_calibrate(hass, sensor, entry):
    result = await options(hass, entry, "calibrate")
    result = await submit(hass, result, {"litres": 50})
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    result = await hass.config_entries.options.async_configure(result["flow_id"])
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["calibration"] == [[0, 0], [500, 1802], [1000, 2475]]
    assert state(hass, "fill_level_liter") == "50.0"


async def test_calibrate_without_sensor(hass, sensor, entry):
    sensor.audible = False
    result = await options(hass, entry, "calibrate")
    result = await submit(hass, result, {"litres": 50})
    if result["type"] is FlowResultType.SHOW_PROGRESS:
        result = await hass.config_entries.options.async_configure(result["flow_id"])
    assert result["errors"] == {"base": "no_measurement"}
    assert "calibration" not in entry.options


async def test_calibrate_needs_a_notification(hass, sensor, entry):
    sensor.notify = None  # nur der gespeicherte Wert ist lesbar
    result = await options(hass, entry, "calibrate")
    result = await submit(hass, result, {"litres": 50})
    if result["type"] is FlowResultType.SHOW_PROGRESS:
        result = await hass.config_entries.options.async_configure(result["flow_id"])
    assert result["errors"] == {"base": "no_measurement"}
    assert "calibration" not in entry.options


async def test_import(hass, sensor, entry, tmp_path):
    path = tmp_path / "x.cwsettings"

    @contextmanager
    def upload(_hass, _file_id):
        yield path

    file_id = {"file": "0" * 32}
    with patch(f"{FLOW}.process_uploaded_file", upload):
        path.write_text("kein JSON")
        result = await options(hass, entry, "import_file")
        result = await submit(hass, result, file_id)
        assert result["errors"] == {"base": "file_invalid"}
        path.write_text(json.dumps({"configurations": [app_entry(capacity_value=92)]}))
        result = await submit(hass, result, file_id)
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options["tank_capacity"] == 92
        assert entry.options["calibration"][-1] == [1000, 2480]

        two = [app_entry(device_name="SSBT0000"), app_entry(device_name="SSBT0001")]
        path.write_text(json.dumps({"configurations": two}))
        result = await submit(hass, await options(hass, entry, "import_file"), file_id)
        assert result["step_id"] == "import_sensor"
        result = await submit(hass, result, {"sensor": "1"})
        assert entry.options["tank_capacity"] == 100


async def test_litres_have_no_default(hass, sensor, entry):
    result = await options(hass, entry, "calibrate")
    with pytest.raises(InvalidData):
        await submit(hass, result, {})
    assert "calibration" not in entry.options
