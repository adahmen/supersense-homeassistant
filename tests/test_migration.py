"""Umstellung von Version 1.0. Adressen und Namen sind erfunden."""

import json
import logging
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.supersense import const

from .test_config_flow import options, submit
from .test_calibration import app_entry

# Die letzte Adresse wurde in 1.0 von Hand klein eingetippt.
OLD = ["02:00:00:00:0A:01", "02:00:00:00:0A:02", "02:00:00:00:0A:03", "02:00:00:00:0a:bc"]
KEYS = ("fill_level_liter", "fill_level_percent", "fill_level_raw", "temperature")


def old_entry(hass, mac, number):
    """Eintrag, Gerät und Entitäten, wie 1.0 sie angelegt hat."""
    entry = MockConfigEntry(
        domain=const.DOMAIN,
        version=1,
        unique_id=mac,
        title=f"Tank {number}",
        data={"mac": mac, "name": f"Tank {number}", "tank_capacity": 80},
    )
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(const.DOMAIN, mac)},
        name=f"Tank {number}",
    )
    ids = {
        key: er.async_get(hass)
        .async_get_or_create(
            "sensor", const.DOMAIN, f"{mac}_{key}", config_entry=entry, device_id=device.id
        )
        .entity_id
        for key in KEYS
    }
    return entry, device.id, ids


async def test_four_old_entries(hass, sensor):
    old = [old_entry(hass, mac, i) for i, mac in enumerate(OLD)]
    assert await hass.config_entries.async_setup(old[0][0].entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    entities, devices = er.async_get(hass), dr.async_get(hass)
    for (entry, device_id, ids), mac in zip(old, (m.upper() for m in OLD)):
        assert entry.version == 2 and entry.options == {"tank_capacity": 80}
        # Ohne Art bleibt es ein Tank: keine Entität in kg.
        assert entities.async_get_entity_id("sensor", const.DOMAIN, f"{mac}_gas_kg") is None
        assert entry.unique_id == entry.data["mac"] == mac
        found = er.async_entries_for_config_entry(entities, entry.entry_id)
        # Gleiche entity_id (und damit Verlauf), nur "Letzte Messung" kommt dazu.
        assert len(found) == 4
        for key in KEYS[:3]:
            assert entities.async_get_entity_id("sensor", const.DOMAIN, f"{mac}_{key}") == ids[key]
        assert entities.async_get(ids["temperature"]) is None
        assert {e.device_id for e in found} == {device_id}
        device = devices.async_get(device_id)
        assert device.identifiers == {(const.DOMAIN, mac)}
        assert device.connections == {(dr.CONNECTION_BLUETOOTH, mac)}
        assert dr.async_entries_for_config_entry(devices, entry.entry_id) == [device]


async def test_address_already_taken(hass, sensor, caplog):
    upper, *_ = old_entry(hass, OLD[3].upper(), 1)
    lower, *_ = old_entry(hass, OLD[3], 2)
    caplog.set_level(logging.WARNING)
    assert await hass.config_entries.async_setup(upper.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert lower.data["mac"] == lower.unique_id == OLD[3]
    assert "zweimal eingerichtet" in caplog.text


async def test_import_finds_device_name_after_migration(hass, sensor, tmp_path):
    """In 1.0 stand unter "name" der Anzeigename, nicht "SSBT..."."""
    entry, *_ = old_entry(hass, OLD[0], 1)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    path = tmp_path / "x.cwsettings"
    two = [app_entry(device_name="SSBT0000"), app_entry(device_name="SSBT1A2B")]
    path.write_text(json.dumps({"configurations": two}))

    @contextmanager
    def upload(_hass, _file_id):
        yield path

    flow = "custom_components.supersense.config_flow"
    with (
        patch(f"{flow}.process_uploaded_file", upload),
        patch(f"{flow}.bluetooth.async_last_service_info") as info,
    ):
        info.return_value = SimpleNamespace(name="SSBT1A2B")
        result = await submit(hass, await options(hass, entry, "import_file"), {"file": "0" * 32})
    assert result["type"] == "create_entry"
