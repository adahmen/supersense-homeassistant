"""Abfrage, Entitäten, Umstellung alter Einträge."""

import asyncio
import gc
from datetime import timedelta
from unittest.mock import patch

import pytest
from bleak.exc import BleakError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.supersense import const

from .conftest import COORDINATOR, MAC


def state(hass, key):
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", const.DOMAIN, f"{MAC}_{key}"
    )
    return hass.states.get(entity_id).state


async def later(hass, freezer, minutes):
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_values_and_disconnect(hass, sensor, entry):
    assert state(hass, "fill_level_percent") == "72.8"  # 1802 von 2475
    assert state(hass, "fill_level_liter") == "72.8"
    assert sensor.connects == sensor.disconnects == 1
    # Der Weckbefehl geht in den Befehlskanal, sonst wird nichts geschrieben.
    assert sensor.writes == [
        ("8d81b2f7-e56f-44bf-94ee-94083f5ea6d7", bytes.fromhex("0e010203040506"), True)
    ]
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_write_without_response(sensor, entry):
    sensor.properties[const.CHAR_COMMAND_UUID] = ["write-without-response"]
    await entry.runtime_data.async_measure()
    assert sensor.writes[-1][2] is False


async def test_read_value_is_shown_but_is_no_new_measurement(hass, sensor, entry):
    coordinator = entry.runtime_data
    first = state(hass, "last_measurement")
    for notify, drop in ((None, False), (bytes.fromhex("18A2999999999999"), False), (None, True)):
        sensor.notify, sensor.drop = notify, drop
        await coordinator.async_refresh()
        assert coordinator.data.raw == 1500 and not coordinator.data.fresh
        assert state(hass, "last_measurement") == first  # keine neue Messung
        with pytest.raises(UpdateFailed, match="Keine neue Messung"):
            await coordinator.async_measure()


async def test_only_notifications_after_wake_count(sensor, entry):
    sensor.early = [bytes.fromhex("0100999999999999")]
    assert (await entry.runtime_data.async_measure()).raw == 1802
    sensor.notify = None
    with pytest.raises(UpdateFailed, match="Keine neue Messung"):
        await entry.runtime_data.async_measure()
    assert entry.runtime_data.data.raw == 1500  # nicht die frühe Meldung


async def test_last_notification_wins(sensor, entry):
    sensor.notify = [bytes.fromhex("1700999999999999"), bytes.fromhex("1750999999999999")]
    assert (await entry.runtime_data.async_measure()).raw == 1750


async def test_failures(sensor, entry):
    measure = entry.runtime_data.async_measure
    sensor.read = None
    for notify, text in (
        (None, "Keine Daten"),
        ("18A2999999999999", "Ungültige"),
        ("9999999999999999", "keinen Messwert"),
    ):
        sensor.notify = bytes.fromhex(notify) if notify else None
        with pytest.raises(UpdateFailed, match=text):
            await measure()
    assert sensor.connects == sensor.disconnects
    sensor.connect_error = BleakError("belegt")
    with pytest.raises(UpdateFailed, match="Keine Verbindung"):
        await measure()
    sensor.audible = False
    with pytest.raises(UpdateFailed, match="nicht zu hören"):
        await measure()


async def test_old_value_expires_and_recovers(hass, sensor, entry, freezer):
    sensor.audible = False
    for _ in range(8):
        await later(hass, freezer, 15.5)
    assert state(hass, "fill_level_liter") == "72.8"  # gut 2 Stunden: gilt noch
    await later(hass, freezer, 15.5)
    assert state(hass, "fill_level_liter") == "unavailable"

    # Wieder zu hören: ein Versuch, aber nicht sofort nach dem letzten.
    sensor.audible = True
    before = sensor.connects
    coordinator = entry.runtime_data
    coordinator.async_heard(None, None)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert sensor.connects == before
    freezer.tick(timedelta(seconds=61))
    coordinator.async_heard(None, None)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert sensor.connects == before + 1
    assert state(hass, "fill_level_liter") == "72.8"


async def test_migration(hass, sensor):
    old = MockConfigEntry(
        domain=const.DOMAIN,
        version=1,
        unique_id=MAC,
        data={"mac": MAC, "name": "Tank", "tank_capacity": 80},
    )
    old.add_to_hass(hass)
    registry = er.async_get(hass)
    temperature = registry.async_get_or_create(
        "sensor", const.DOMAIN, f"{MAC}_temperature", config_entry=old
    )
    assert await hass.config_entries.async_setup(old.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert old.version == 2 and old.options["tank_capacity"] == 80
    assert registry.async_get(temperature.entity_id) is None
    assert state(hass, "fill_level_liter") == "58.2"


async def test_unexpected_errors_keep_last_value(hass, sensor, entry):
    async def broken(*_):
        raise EOFError

    sensor.start_notify = broken
    await entry.runtime_data.async_refresh()
    assert state(hass, "fill_level_liter") == "72.8"
    with pytest.raises(UpdateFailed, match="Keine Verbindung"):
        await entry.runtime_data.async_measure()
    assert sensor.connects == sensor.disconnects


async def test_broken_disconnect(sensor, entry):
    async def broken():
        raise BrokenPipeError

    sensor.disconnect = broken
    assert (await entry.runtime_data.async_measure()).raw == 1802


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.properties.pop(const.CHAR_COMMAND_UUID),
        lambda s: s.properties.update({const.CHAR_COMMAND_UUID: ["read", "notify"]}),
        lambda s: s.properties.update({const.CHAR_LEVEL_UUID: ["read", "write"]}),
        lambda s: s.properties.pop(const.CHAR_LEVEL_UUID),
        lambda s: setattr(s, "service", "0000180a-0000-1000-8000-00805f9b34fb"),
    ],
)
async def test_nothing_written_to_unexpected_device(sensor, entry, caplog, change):
    change(sensor)
    writes = len(sensor.writes)
    with pytest.raises(UpdateFailed, match="nichts geschrieben"):
        await entry.runtime_data.async_measure()
    assert len(sensor.writes) == writes
    assert sensor.connects == sensor.disconnects
    assert "WARNING" in caplog.text and "nichts geschrieben" in caplog.text


async def test_rejected_command_is_a_failure(sensor, entry):
    async def rejected(*_, **__):
        raise BleakError("abgelehnt")

    sensor.write_gatt_char = rejected
    with pytest.raises(UpdateFailed, match="Weckbefehl"):
        await entry.runtime_data.async_measure()
    assert sensor.connects == sensor.disconnects


async def test_hanging_read_does_not_block_wake(sensor, entry):
    async def hang(_):
        await asyncio.sleep(60)

    sensor.read_gatt_char = hang
    assert (await entry.runtime_data.async_measure()).raw == 1802
    sensor.notify = None  # weder Meldung noch gelesener Wert
    with pytest.raises(UpdateFailed, match="Keine Daten"):
        await entry.runtime_data.async_measure()
    assert sensor.connects == sensor.disconnects


async def test_one_extra_attempt_per_interval(hass, sensor, entry, freezer):
    coordinator = entry.runtime_data
    sensor.connect_error = BleakError("belegt")
    with pytest.raises(UpdateFailed):
        await coordinator.async_measure()
    coordinator._debounced_refresh.cooldown = 0
    before = sensor.connects

    async def heard_every_minute(minutes):
        for _ in range(minutes):
            freezer.tick(timedelta(seconds=61))
            coordinator.async_heard(None, None)
            await hass.async_block_till_done(wait_background_tasks=True)

    await heard_every_minute(10)
    assert sensor.connects == before + 1
    await heard_every_minute(10)  # das nächste Intervall (15 min) hat begonnen
    assert sensor.connects == before + 2


async def start_hanging_query(hass, sensor, entry, how):
    """Startet eine Abfrage, die von selbst nicht endet."""
    coordinator = entry.runtime_data
    sensor.notify = sensor.read = None
    before = sensor.connects
    task = None
    if how == "geplant":
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=16))
    elif how == "gehört":
        coordinator._last_failed = True
        coordinator._last_attempt = dt_util.utcnow() - timedelta(minutes=2)
        coordinator.async_heard(None, None)
    else:
        task = hass.async_create_task(coordinator.async_measure())
    await asyncio.sleep(0.1)
    assert sensor.connects == before + 1
    return task


@pytest.mark.parametrize("how", ["geplant", "gehört", "abgleich"])
async def test_unload_cancels_query(hass, sensor, entry, how):
    with patch(f"{COORDINATOR}.QUERY_TIMEOUT", 30):
        task = await start_hanging_query(hass, sensor, entry, how)
        async with asyncio.timeout(3):
            assert await hass.config_entries.async_unload(entry.entry_id)
    assert sensor.connects == sensor.disconnects
    if task:
        with pytest.raises(UpdateFailed, match="abgebrochen"):
            await task


async def test_cancelled_measurement_disconnects(hass, sensor, entry):
    with patch(f"{COORDINATOR}.QUERY_TIMEOUT", 30):
        task = await start_hanging_query(hass, sensor, entry, "abgleich")
        task.cancel()  # Dialog geschlossen
        with pytest.raises(asyncio.CancelledError):
            await task
    assert sensor.connects == sensor.disconnects


async def test_cancel_after_failure_leaves_no_unretrieved_error(hass, sensor, entry):
    reported = []
    hass.loop.set_exception_handler(lambda _, context: reported.append(context))

    async def fail_while_cancelled():
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError as err:
            raise UpdateFailed("beim Abbrechen gescheitert") from err

    entry.runtime_data._locked_query = fail_while_cancelled
    task = hass.async_create_task(entry.runtime_data.async_measure())
    await asyncio.sleep(0)
    task.cancel()
    await asyncio.wait({task})
    assert task.cancelled()
    del task
    gc.collect()
    assert not reported


async def test_hanging_command_is_a_failure(sensor, entry):
    async def hang(*_, **__):
        await asyncio.sleep(60)

    sensor.write_gatt_char = hang
    with pytest.raises(UpdateFailed, match="Weckbefehl"):
        await entry.runtime_data.async_measure()
    assert entry.runtime_data.data.raw == 1802  # nicht der nur gelesene Wert
    assert sensor.connects == sensor.disconnects
