"""Sensoren des SuperSense."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfMass,
    UnitOfVolume,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, KIND_GAS, KIND_TANK
from .coordinator import SuperSenseConfigEntry, SuperSenseCoordinator

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class SuperSenseSensorDescription(SensorEntityDescription):
    """Beschreibung mit der Funktion, die den Wert liefert."""

    value_fn: Callable[[SuperSenseCoordinator], float | int | datetime | None]
    # None: bei beiden Arten.
    kind: str | None = None


SENSORS = (
    SuperSenseSensorDescription(
        key="fill_level_liter",
        translation_key="fill_level_liter",
        native_unit_of_measurement=UnitOfVolume.LITERS,
        device_class=SensorDeviceClass.VOLUME_STORAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        icon="mdi:water",
        value_fn=lambda c: c.amount,
        kind=KIND_TANK,
    ),
    SuperSenseSensorDescription(
        key="gas_kg",
        translation_key="gas_kg",
        native_unit_of_measurement=UnitOfMass.KILOGRAMS,
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:propane-tank",
        value_fn=lambda c: c.amount,
        kind=KIND_GAS,
    ),
    SuperSenseSensorDescription(
        key="fill_level_percent",
        translation_key="fill_level_percent",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        icon="mdi:water-percent",
        value_fn=lambda c: c.percent,
    ),
    SuperSenseSensorDescription(
        key="fill_level_raw",
        translation_key="fill_level_raw",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:water-outline",
        value_fn=lambda c: c.data.raw,
    ),
    SuperSenseSensorDescription(
        key="last_measurement",
        translation_key="last_measurement",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda c: c.last_notified,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SuperSenseConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Legt die Entitäten zur Art an und entfernt die der anderen Art."""
    coordinator = entry.runtime_data
    registry = er.async_get(hass)
    gas = coordinator.kind == KIND_GAS
    wanted = []
    for description in SENSORS:
        unique_id = f"{coordinator.mac}_{description.key}"
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
        if description.kind not in (None, coordinator.kind):
            if entity_id:
                registry.async_remove(entity_id)
            continue
        if gas and description.key == "fill_level_raw":
            # Ohne Abgleich ist der Rohwert das Einzige, was es zu sehen gibt.
            description = replace(description, entity_registry_enabled_default=True)
            if entity_id and (
                registry.async_get(entity_id).disabled_by
                is er.RegistryEntryDisabler.INTEGRATION
            ):
                registry.async_update_entity(entity_id, disabled_by=None)
        elif gas and description.key == "fill_level_percent":
            description = replace(description, icon="mdi:percent")
        wanted.append(SuperSenseSensor(coordinator, description))
    async_add_entities(wanted)


class SuperSenseSensor(CoordinatorEntity[SuperSenseCoordinator], SensorEntity):
    """Ein Wert des SuperSense."""

    entity_description: SuperSenseSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SuperSenseCoordinator,
        description: SuperSenseSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.mac}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.mac)},
            connections={(CONNECTION_BLUETOOTH, coordinator.mac)},
            name=coordinator.config_entry.title,
            manufacturer="Comworks",
            model="SuperSense",
        )

    @property
    def available(self) -> bool:
        """Verfügbar, sobald es einen gültigen Messwert gibt."""
        return super().available and self.coordinator.data is not None

    @property
    def native_value(self) -> float | int | datetime | None:
        """Aktueller Wert."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator)
