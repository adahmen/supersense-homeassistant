"""Debug-Log für Tester. Die Adresse ist erfunden."""

import logging

from bleak.exc import BleakError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.supersense import const

from .conftest import MAC

PARTS = ("02:00:00:00:1A:2B", "02_00_00_00_1A_2B", "02-00-00-00-1a-2b")


def own_log(caplog):
    return "\n".join(
        r.getMessage()
        for r in caplog.records
        if r.name.startswith("custom_components.supersense")
    )


async def test_debug_log(hass, sensor, caplog):
    caplog.set_level(logging.DEBUG, logger="custom_components.supersense")
    entry = MockConfigEntry(
        domain=const.DOMAIN,
        version=2,
        title=MAC,  # ein Name, in dem die Adresse steht
        unique_id=MAC,
        data={"mac": MAC, "name": ""},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    sensor.connect_error = BleakError(f"/org/bluez/hci0/dev_{PARTS[1]} {PARTS[2]} {MAC}")
    await entry.runtime_data.async_refresh()

    log = own_log(caplog)
    assert "SuperSense 1A2B" in log
    for part in PARTS:
        assert part not in log
    for uuid in (const.CHAR_LEVEL_UUID, const.CHAR_COMMAND_UUID):
        assert f"Merkmal {uuid}" in log
    assert "read,notify" in log
    assert "1802999999999999 = (1802, 9999, 9999, 9999)" in log
    assert "gemeldet nach dem Weckbefehl" in log
