"""Alle Formulare lassen sich so umwandeln, wie die Oberfläche es braucht.

Neuere Home-Assistant-Versionen nutzen dafür probatio, ältere voluptuous_serialize.
"""

import json
from contextlib import contextmanager
from unittest.mock import patch

from homeassistant.config_entries import SOURCE_USER
from homeassistant.helpers import config_validation as cv

from custom_components.supersense import const

from .conftest import MAC
from .test_calibration import app_entry
from .test_config_flow import FLOW, INFO, options, submit

try:
    from probatio import to_field_list
except ImportError:  # Home Assistant 2024.12
    from voluptuous_serialize import convert as to_field_list


def convert(result, step):
    assert result["step_id"] == step
    fields = to_field_list(
        result["data_schema"], custom_serializer=cv.custom_serializer
    )
    json.dumps(fields)
    return [field["name"] for field in fields]


async def test_setup_forms(hass, sensor):
    async def start():
        return await hass.config_entries.flow.async_init(
            const.DOMAIN, context={"source": SOURCE_USER}
        )

    with patch(f"{FLOW}.bluetooth.async_discovered_service_info", return_value=[INFO]):
        result = await start()
        assert convert(result, "user") == ["mac"]
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"mac": MAC})
        assert convert(result, "setup") == ["name", "kind"]
        hass.config_entries.flow.async_abort(result["flow_id"])
        for kind, step in (("tank", "size"), ("gas", "size_gas")):
            result = await start()
            configure = hass.config_entries.flow.async_configure
            result = await configure(result["flow_id"], {"mac": MAC})
            result = await configure(result["flow_id"], {"name": "x", "kind": kind})
            assert convert(result, step) == ["tank_capacity"]
            hass.config_entries.flow.async_abort(result["flow_id"])
    with patch(f"{FLOW}.bluetooth.async_discovered_service_info", return_value=[]):
        assert convert(await start(), "manual") == ["mac"]


async def test_option_forms(hass, sensor, entry, tmp_path):
    assert convert(await options(hass, entry, "general"), "general") == [
        "tank_capacity",
        "interval",
    ]
    assert convert(await options(hass, entry, "calibrate"), "calibrate") == ["litres"]
    assert len(convert(await options(hass, entry, "points"), "points")) == 6
    result = await options(hass, entry, "import_file")
    assert convert(result, "import_file") == ["file"]

    path = tmp_path / "x.cwsettings"
    two = [app_entry(device_name="SSBT0000"), app_entry(device_name="SSBT0001")]
    path.write_text(json.dumps({"configurations": two}))

    @contextmanager
    def upload(_hass, _file_id):
        yield path

    with patch(f"{FLOW}.process_uploaded_file", upload):
        result = await submit(hass, result, {"file": "0" * 32})
    assert convert(result, "import_sensor") == ["sensor"]


async def test_gas_and_point_forms(hass, sensor, entry):
    assert convert(await options(hass, entry, "type"), "type") == ["kind"]
    hass.config_entries.async_update_entry(
        entry, options={"tank_capacity": 100, "calibration": [[0, 0], [500, 1802], [1000, 2475]]}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    fields = convert(await options(hass, entry, "points"), "points_between")
    assert fields[-1] == "keep" and len(fields) == 7
    hass.config_entries.async_update_entry(entry, options={"kind": "gas", "tank_capacity": 11})
    await hass.async_block_till_done(wait_background_tasks=True)
    for step, names in (
        ("general_gas", ["tank_capacity", "interval"]),
        ("calibrate_gas", ["litres"]),
        ("import_file_gas", ["file"]),
    ):
        assert convert(await options(hass, entry, step), step) == names
