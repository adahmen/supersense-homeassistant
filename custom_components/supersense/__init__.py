"""SuperSense Füllstandssensor für Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.components import bluetooth
from homeassistant.const import CONF_MAC, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_KIND,
    CONF_TANK_CAPACITY,
    DEFAULT_TANK_CAPACITY,
    DOMAIN,
    KIND_TANK,
)
from .coordinator import SuperSenseConfigEntry, SuperSenseCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: SuperSenseConfigEntry) -> bool:
    """Richtet einen Sensor ein."""
    coordinator = SuperSenseCoordinator(hass, entry)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(
        bluetooth.async_register_callback(
            hass,
            coordinator.async_heard,
            bluetooth.BluetoothCallbackMatcher(
                address=coordinator.mac, connectable=True
            ),
            bluetooth.BluetoothScanningMode.ACTIVE,
        )
    )
    entry.async_on_unload(entry.add_update_listener(_async_options_changed))
    # Eine Abfrage dauert bis zu 75 s und darf den Start nicht aufhalten.
    entry.async_create_background_task(
        hass, coordinator.async_refresh(), "supersense erste Abfrage"
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SuperSenseConfigEntry) -> bool:
    """Entfernt einen Sensor."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: SuperSenseConfigEntry) -> bool:
    """Version 1: Tankgröße lag in den Daten, dazu ein unbelegter Temperatursensor."""
    if entry.version > 2:
        return False
    if entry.version == 1:
        data = dict(entry.data)
        capacity = data.pop(CONF_TANK_CAPACITY, DEFAULT_TANK_CAPACITY)
        old = data[CONF_MAC]
        registry = er.async_get(hass)
        if temperature := registry.async_get_entity_id(
            "sensor", DOMAIN, f"{old}_temperature"
        ):
            registry.async_remove(temperature)
        mac = data[CONF_MAC] = _normalize_address(hass, entry, old)
        unique_id = entry.unique_id
        if mac != old:
            _rename_address(hass, entry, old, mac)
            unique_id = mac
        hass.config_entries.async_update_entry(
            entry,
            data=data,
            options={CONF_TANK_CAPACITY: capacity, **entry.options},
            unique_id=unique_id,
            version=2,
        )
    return True


def _normalize_address(
    hass: HomeAssistant, entry: SuperSenseConfigEntry, old: str
) -> str:
    """Großschreibung mit Doppelpunkten; nur so findet Home Assistant den Sensor."""
    mac = old.strip().upper().replace("-", ":")
    if mac != old and any(
        other.entry_id != entry.entry_id and other.data.get(CONF_MAC) == mac
        for other in hass.config_entries.async_entries(DOMAIN)
    ):
        _LOGGER.warning(
            "Der Sensor mit der Adresse auf %s ist zweimal eingerichtet. Bitte den "
            "Eintrag „%s“ löschen",
            mac[-5:],
            entry.title,
        )
        return old
    return mac


def _rename_address(
    hass: HomeAssistant, entry: SuperSenseConfigEntry, old: str, new: str
) -> None:
    """Entitäten und Gerät ziehen mit; die entity_id und der Verlauf bleiben."""
    entities = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entities, entry.entry_id):
        if entity.unique_id.startswith(f"{old}_"):
            entities.async_update_entity(
                entity.entity_id, new_unique_id=new + entity.unique_id[len(old) :]
            )
    devices = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        devices.async_update_device(
            device.id,
            new_identifiers={
                (domain, new if value == old else value)
                for domain, value in device.identifiers
            },
            new_connections={
                (kind, new if value == old else value)
                for kind, value in device.connections
            },
        )


async def _async_options_changed(
    hass: HomeAssistant, entry: SuperSenseConfigEntry
) -> None:
    """Rechnet mit den neuen Einstellungen weiter, ohne neu zu verbinden."""
    coordinator = entry.runtime_data
    if entry.options.get(CONF_KIND, KIND_TANK) != coordinator.kind:
        # Andere Art, andere Entitäten.
        hass.config_entries.async_schedule_reload(entry.entry_id)
        return
    interval_changed = coordinator.apply_options()
    coordinator.async_update_listeners()
    if interval_changed:
        # Nicht warten: vorher sind vielleicht andere Sensoren an der Reihe.
        entry.async_create_background_task(
            hass, coordinator.async_request_refresh(), "supersense neuer Abstand"
        )
