"""Mehrere Sensoren an einem Home Assistant. Alle Adressen sind erfunden."""

import asyncio
from datetime import timedelta
from unittest.mock import patch

from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.supersense import const

MACS = [f"02:00:00:00:00:{i:02X}" for i in range(1, 5)]


async def test_four_sensors_one_connection_at_a_time(hass, sensor):
    active = most = 0
    establish, disconnect = sensor.establish, sensor.disconnect

    async def counting_establish(*args, **kwargs):
        nonlocal active, most
        active += 1
        most = max(most, active)
        await asyncio.sleep(0.02)
        return await establish(*args, **kwargs)

    async def counting_disconnect():
        nonlocal active
        active -= 1
        await disconnect()

    sensor.establish, sensor.disconnect = counting_establish, counting_disconnect
    sensor.notify = None  # jede Abfrage nutzt ihre Zeitgrenze (0,2 s) ganz aus
    entries = [
        MockConfigEntry(
            domain=const.DOMAIN,
            version=2,
            title=f"Tank {mac[-1]}",
            unique_id=mac,
            data={"mac": mac, "name": ""},
        )
        for mac in MACS
    ]
    with patch(
        "custom_components.supersense.coordinator.establish_connection",
        counting_establish,
    ):
        for entry in entries:
            entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entries[0].entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)

    assert most == 1
    # Gewartet wurde länger als die Zeitgrenze, abgelaufen ist trotzdem keiner.
    assert [e.runtime_data.data.raw for e in entries] == [1500] * 4
    assert sensor.connects == sensor.disconnects == 4


async def test_waiting_sensor_is_not_queued_twice(hass, sensor, entry):
    coordinator = entry.runtime_data
    before = sensor.connects
    async with coordinator._lock:  # ein anderer Sensor ist dran
        task = hass.async_create_task(coordinator.async_measure())
        await asyncio.sleep(0)
        coordinator._last_failed = True
        coordinator._last_attempt = dt_util.utcnow() - timedelta(minutes=2)
        coordinator.async_heard(None, None)
        assert coordinator._pending == 1
    await task
    assert sensor.connects == before + 1
