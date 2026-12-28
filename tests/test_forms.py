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
        assert convert(result, "setup") == ["name", "tank_capacity"]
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
