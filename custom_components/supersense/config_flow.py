"""Einrichtung und Einstellungen des SuperSense über die Oberfläche."""

from __future__ import annotations

import asyncio
import math
import re
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import bluetooth
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.components.file_upload import process_uploaded_file
from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_MAC, CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    FileSelector,
    FileSelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
)
from homeassistant.helpers.update_coordinator import UpdateFailed

from . import calibration
from .calibration import CalibrationError
from .const import (
    CONF_CALIBRATION,
    CONF_GAS_SET,
    CONF_INTERVAL,
    CONF_KIND,
    CONF_TANK_CAPACITY,
    DEFAULT_GAS_CAPACITY,
    DEFAULT_INTERVAL,
    DEFAULT_NAME,
    DEFAULT_TANK_CAPACITY,
    DOMAIN,
    KIND_GAS,
    KIND_TANK,
    MAX_INTERVAL,
    MAX_TANK_CAPACITY,
    MIN_GAS_CAPACITY,
    MIN_INTERVAL,
    MIN_TANK_CAPACITY,
    NAME_PREFIX,
    SERVICE_UUID,
)
from .coordinator import Measurement, SuperSenseConfigEntry, working_points

CONF_FILE = "file"
CONF_KEEP = "keep"
CONF_LITRES = "litres"
CONF_SENSOR = "sensor"
MAX_FILE_BYTES = 1_000_000


def _number(
    low: float, high: float, unit: str | None = None, step: float = 1
) -> NumberSelector:
    config = NumberSelectorConfig(
        min=low, max=high, step=step, mode=NumberSelectorMode.BOX
    )
    if unit:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


def _whole(low: int, high: int, unit: str | None = None) -> vol.All:
    return vol.All(_number(low, high, unit), vol.Coerce(int))


CAPACITY = _whole(MIN_TANK_CAPACITY, MAX_TANK_CAPACITY, "L")
# Eine Nachkommastelle; gerundet wird nach dem Absenden.
GAS_CAPACITY = vol.All(
    _number(MIN_GAS_CAPACITY, MAX_TANK_CAPACITY, "kg", 0.1), vol.Coerce(float)
)
KIND = SelectSelector(
    SelectSelectorConfig(options=[KIND_TANK, KIND_GAS], translation_key="kind")
)


def is_supersense(info: BluetoothServiceInfoBleak) -> bool:
    """Am Dienst oder am Namen zu erkennen; oft kommt nur eines von beiden an."""
    return SERVICE_UUID in [uuid.lower() for uuid in info.service_uuids] or (
        info.name or ""
    ).startswith(NAME_PREFIX)


class SuperSenseConfigFlow(ConfigFlow, domain=DOMAIN):
    """Einrichtung."""

    VERSION = 2

    def __init__(self) -> None:
        self._mac = ""
        self._names: dict[str, str] = {}
        self._title = ""
        self._kind = KIND_TANK

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: SuperSenseConfigEntry) -> OptionsFlow:
        """Einstellungen."""
        return SuperSenseOptionsFlow()

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Von Home Assistant entdeckt."""
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        self._mac = discovery_info.address
        name = discovery_info.name or discovery_info.address
        self._names[self._mac] = name
        self.context["title_placeholders"] = {"name": name}
        return await self.async_step_setup()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Sensor aus der Liste wählen."""
        if user_input is not None:
            return await self._choose(user_input[CONF_MAC])
        configured = self._async_current_ids()
        self._names = {
            info.address: info.name or info.address
            for info in bluetooth.async_discovered_service_info(self.hass)
            if is_supersense(info) and info.address not in configured
        }
        if not self._names:
            return await self.async_step_manual()
        choices = {mac: f"{name} ({mac})" for mac, name in self._names.items()}
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_MAC): vol.In(choices)}),
        )

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Kein Sensor zu hören: Adresse eintippen."""
        errors = {}
        if user_input is not None:
            mac = user_input[CONF_MAC].strip().upper().replace("-", ":")
            if re.fullmatch(r"([0-9A-F]{2}:){5}[0-9A-F]{2}", mac):
                return await self._choose(mac)
            errors[CONF_MAC] = "invalid_mac"
        return self.async_show_form(
            step_id="manual",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_MAC): str}), user_input
            ),
            errors=errors,
        )

    async def _choose(self, mac: str) -> ConfigFlowResult:
        await self.async_set_unique_id(mac, raise_on_progress=False)
        self._abort_if_unique_id_configured()
        self._mac = mac
        return await self.async_step_setup()

    async def async_step_setup(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name und Art."""
        if user_input is not None:
            self._title = user_input[CONF_NAME]
            self._kind = user_input[CONF_KIND]
            if self._kind == KIND_GAS:
                return await self.async_step_size_gas()
            return await self.async_step_size()
        return self.async_show_form(
            step_id="setup",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
                    vol.Required(CONF_KIND, default=KIND_TANK): KIND,
                }
            ),
            description_placeholders={
                "sensor": self._names.get(self._mac, self._mac)
            },
        )

    async def async_step_size(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Tankgröße."""
        return self._size("size", CAPACITY, DEFAULT_TANK_CAPACITY, user_input)

    async def async_step_size_gas(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Füllmenge der Gasflasche."""
        return self._size("size_gas", GAS_CAPACITY, DEFAULT_GAS_CAPACITY, user_input)

    def _size(
        self,
        step_id: str,
        validator: vol.All,
        default: int,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        if user_input is not None:
            capacity = user_input[CONF_TANK_CAPACITY]
            if self._kind == KIND_GAS:
                capacity = round(capacity, 1)
            return self.async_create_entry(
                title=self._title,
                data={
                    CONF_MAC: self._mac,
                    # Gerätename "SSBT...": ordnet die Datei aus der App zu.
                    CONF_NAME: self._names.get(self._mac, ""),
                },
                options={
                    CONF_KIND: self._kind,
                    CONF_TANK_CAPACITY: capacity,
                },
            )
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {vol.Required(CONF_TANK_CAPACITY, default=default): validator}
            ),
        )


def _read_upload(hass: HomeAssistant, file_id: str) -> list[dict[str, Any]]:
    with process_uploaded_file(hass, file_id) as path:
        if Path(path).stat().st_size > MAX_FILE_BYTES:
            raise CalibrationError("file_invalid")
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as err:
            raise CalibrationError("file_invalid") from err
    return calibration.read_app_file(text)


class SuperSenseOptionsFlow(OptionsFlow):
    """Art, Größe, Abstand der Messungen und Abgleich."""

    def __init__(self) -> None:
        self._litres: float | None = None
        self._task: asyncio.Task[Measurement] | None = None
        self._entries: list[dict[str, Any]] = []

    @property
    def _gas(self) -> bool:
        return self.config_entry.options.get(CONF_KIND) == KIND_GAS

    def _step(self, name: str) -> str:
        """Gasflaschen haben eigene Formulare mit eigenen Texten."""
        return f"{name}_gas" if self._gas else name

    @property
    def _capacity(self) -> float:
        default = DEFAULT_GAS_CAPACITY if self._gas else DEFAULT_TANK_CAPACITY
        return self.config_entry.options.get(CONF_TANK_CAPACITY, default)

    @property
    def _points(self) -> calibration.Points:
        return working_points(self.config_entry.options)

    def _save(self, **changes: Any) -> ConfigFlowResult:
        return self.async_create_entry(data={**self.config_entry.options, **changes})

    def _save_points(self, points: calibration.Points, **more: Any) -> ConfigFlowResult:
        stored = [list(p) for p in points]
        if self._gas:  # selbst gesetzt: zählt auch, wenn es wie eine Vorgabe aussieht
            more[CONF_GAS_SET] = stored
        return self._save(**{CONF_CALIBRATION: stored, **more})

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Auswahl."""
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                self._step("general"),
                "type",
                self._step("calibrate"),
                "points",
                self._step("import_file"),
            ],
        )

    async def async_step_type(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Tank oder Gasflasche. Größe und Stützpunkte bleiben."""
        if user_input is not None:
            kind = user_input[CONF_KIND]
            capacity = self._capacity
            if kind == KIND_TANK:  # Tanks haben ganze Liter
                capacity = max(MIN_TANK_CAPACITY, math.floor(capacity + 0.5))
            return self._save(**{CONF_KIND: kind, CONF_TANK_CAPACITY: capacity})
        current = KIND_GAS if self._gas else KIND_TANK
        return self.async_show_form(
            step_id="type",
            data_schema=vol.Schema({vol.Required(CONF_KIND, default=current): KIND}),
        )

    async def async_step_general(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Größe und Abstand."""
        if user_input is not None:
            if self._gas:
                capacity = round(user_input[CONF_TANK_CAPACITY], 1)
                user_input = {**user_input, CONF_TANK_CAPACITY: capacity}
            return self._save(**user_input)
        interval = self.config_entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)
        return self.async_show_form(
            step_id=self._step("general"),
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_TANK_CAPACITY, default=self._capacity): (
                        GAS_CAPACITY if self._gas else CAPACITY
                    ),
                    vol.Required(CONF_INTERVAL, default=interval): _whole(
                        MIN_INTERVAL, MAX_INTERVAL, "min"
                    ),
                }
            ),
        )

    async_step_general_gas = async_step_general

    # Abgleich mit einer bekannten Menge -----------------------------------

    async def async_step_calibrate(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Bekannte Menge angeben."""
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        if user_input is not None:
            self._litres = user_input[CONF_LITRES]
            return await self.async_step_measure()
        return self._show_calibrate()

    async_step_calibrate_gas = async_step_calibrate

    def _show_calibrate(self, error: str | None = None) -> ConfigFlowResult:
        if self._gas:
            error = {"litres_range": "kg_range", "does_not_fit": "does_not_fit_gas"}.get(
                error, error
            )
        amount = _number(0, self._capacity, "kg" if self._gas else "L",
                         0.1 if self._gas else 1)
        return self.async_show_form(
            step_id=self._step("calibrate"),
            # Ohne Vorbelegung: bloßes Bestätigen darf keinen Punkt setzen.
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_LITRES): amount}),
                None if self._litres is None else {CONF_LITRES: self._litres},
            ),
            errors={"base": error} if error else {},
        )

    async def async_step_measure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Frisch messen; dauert bis zu 75 Sekunden."""
        if self._task is None:
            self._task = self.hass.async_create_task(
                self.config_entry.runtime_data.async_measure()
            )
        if not self._task.done():
            return self.async_show_progress(
                step_id="measure", progress_action="measure", progress_task=self._task
            )
        return self.async_show_progress_done(next_step_id="measured")

    async def async_step_measured(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Messung übernehmen."""
        if self._task is None:
            return self._show_calibrate()
        task, self._task = self._task, None
        try:
            raw = (await task).raw
        except UpdateFailed:
            return self._show_calibrate("no_measurement")
        try:
            points = calibration.remember(
                self._points, self._litres or 0.0, self._capacity, raw
            )
        except CalibrationError as err:
            return self._show_calibrate(err.key)
        return self._save_points(points)

    # Rohwerte von Hand ----------------------------------------------------

    async def async_step_points(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Rohwerte je Prozentstufe; Punkte dazwischen bleiben, wenn gewünscht."""
        errors = {}
        points = self._points
        between = calibration.between(points)
        if user_input is not None:
            keep = between if user_input.get(CONF_KEEP, True) else []
            try:
                return self._save_points(
                    calibration.from_steps(
                        {step: user_input.get(f"p{step}") for step in calibration.STEPS},
                        keep,
                    )
                )
            except CalibrationError as err:
                errors["base"] = err.key
        current = {f"p{at // 10}": raw for at, raw in points if at % 200 == 0}
        fields: dict[vol.Marker, Any] = {
            vol.Optional(f"p{step}"): _whole(0, calibration.RAW_MAX)
            for step in calibration.STEPS
        }
        if between:
            fields[vol.Required(CONF_KEEP, default=True)] = bool
        return self.async_show_form(
            step_id="points_between" if between else "points",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(fields), current if user_input is None else user_input
            ),
            errors=errors,
            description_placeholders={
                "points": ", ".join(f"{at / 10:g} % → {raw}" for at, raw in between)
            },
        )

    async_step_points_between = async_step_points

    # Datei aus der SuperSense-App -------------------------------------------

    async def async_step_import_file(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Datei hochladen."""
        error = None
        if user_input is not None:
            try:
                self._entries = await self.hass.async_add_executor_job(
                    _read_upload, self.hass, user_input[CONF_FILE]
                )
                index = calibration.pick_entry(self._entries, self._device_name())
                if index is None:
                    return await self.async_step_import_sensor()
                return self._save_entry(index)
            except CalibrationError as err:
                error = err.key
        return self.async_show_form(
            step_id=self._step("import_file"),
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_FILE): FileSelector(
                        FileSelectorConfig(accept=".cwsettings,.json")
                    )
                }
            ),
            errors={"base": error} if error else {},
        )

    async_step_import_file_gas = async_step_import_file

    def _device_name(self) -> str:
        """Der Name "SSBT..." des Sensors, für die Zuordnung in der Datei."""
        name = self.config_entry.data.get(CONF_NAME, "")
        if name.startswith(NAME_PREFIX):
            return name
        # Aus 1.0 stammt hier der Anzeigename: den Funknamen nehmen.
        info = bluetooth.async_last_service_info(
            self.hass, self.config_entry.data[CONF_MAC], connectable=True
        )
        return (info.name if info else None) or name

    async def async_step_import_sensor(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Die Datei enthält mehrere Sensoren."""
        error = None
        if user_input is not None:
            try:
                return self._save_entry(int(user_input[CONF_SENSOR]))
            except CalibrationError as err:
                error = err.key
        options = [
            SelectOptionDict(
                value=str(i),
                label=f"{entry.get('device_name') or '?'} / {entry.get('sensor_number')}",
            )
            for i, entry in enumerate(self._entries)
        ]
        return self.async_show_form(
            step_id="import_sensor",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SENSOR): SelectSelector(
                        SelectSelectorConfig(options=options)
                    )
                }
            ),
            errors={"base": error} if error else {},
        )

    def _save_entry(self, index: int) -> ConfigFlowResult:
        capacity, points = calibration.evaluate_entry(self._entries[index], self._gas)
        if points is None:  # nur die Größe; der Abgleich bleibt
            return self._save(**{CONF_TANK_CAPACITY: capacity})
        return self._save_points(points, **{CONF_TANK_CAPACITY: capacity})
