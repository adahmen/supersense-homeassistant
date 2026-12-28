"""Fragt den SuperSense regelmäßig über eine kurze Bluetooth-Verbindung ab.

Der Sensor nimmt nur einen Teilnehmer an. Deshalb wird nach jeder Messung
wieder getrennt, damit auch die App oder ein anderes Anzeigegerät an die Reihe
kommen.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_MAC
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from . import calibration
from .const import (
    CHAR_COMMAND_UUID,
    CHAR_LEVEL_UUID,
    CONF_CALIBRATION,
    CONF_GAS_SET,
    CONF_INTERVAL,
    CONF_KIND,
    CONF_TANK_CAPACITY,
    CONNECT_TIMEOUT,
    DEFAULT_GAS_CAPACITY,
    DEFAULT_INTERVAL,
    DEFAULT_TANK_CAPACITY,
    DISCONNECT_TIMEOUT,
    DOMAIN,
    KIND_GAS,
    KIND_TANK,
    MIN_MAX_AGE,
    QUERY_TIMEOUT,
    READ_TIMEOUT,
    RETRY_GAP,
    SERVICE_UUID,
    WAKE_COMMAND,
    WAKE_DELAY,
)
from .protocol import NO_VALUE, decode_payload

_LOGGER = logging.getLogger(__name__)

# Eine Sperre für alle SuperSense: der Adapter baut nur eine Verbindung auf einmal auf.
QUERY_LOCK: HassKey[asyncio.Lock] = HassKey(f"{DOMAIN}_query_lock")

# So kann eine Verbindung scheitern; OSError schließt TimeoutError ein.
BLE_ERRORS = (BleakError, EOFError, OSError)

ADDRESS = re.compile(r"(?:[0-9A-Fa-f]{2}[:_-]){5}[0-9A-Fa-f]{2}")


def redact(value: object) -> str:
    """Text fürs Log ohne Bluetooth-Adressen."""
    return ADDRESS.sub("**:**", str(value))


type SuperSenseConfigEntry = ConfigEntry[SuperSenseCoordinator]


@dataclass(frozen=True)
class Measurement:
    """Eine Messung."""

    raw: int
    time: datetime
    # True: nach dem Weckbefehl gemeldet. False: nur gelesen, womöglich alt.
    fresh: bool


def working_points(options: Mapping[str, Any]) -> calibration.Points:
    """Die Punkte, mit denen je nach Art gearbeitet wird; auch unvollständig."""

    def points(key: str) -> calibration.Points:
        return [(at, raw) for at, raw in options.get(key) or ()]

    if options.get(CONF_KIND, KIND_TANK) == KIND_GAS:
        return calibration.gas_points(points(CONF_CALIBRATION), points(CONF_GAS_SET))
    return calibration.tank_points(
        points(CONF_CALIBRATION) or calibration.DEFAULT_POINTS
    )


class SuperSenseCoordinator(DataUpdateCoordinator[Measurement]):
    """Holt Messwerte und rechnet sie in Füllstände um."""

    config_entry: SuperSenseConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SuperSenseConfigEntry) -> None:
        # Im Log nur die letzten vier Zeichen der Adresse.
        short_id = entry.data[CONF_MAC].replace(":", "")[-4:]
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"SuperSense {short_id}",
            update_interval=timedelta(minutes=DEFAULT_INTERVAL),
        )
        self.mac: str = entry.data[CONF_MAC]
        self._lock = hass.data.setdefault(QUERY_LOCK, asyncio.Lock())
        self._pending = 0  # laufende und wartende Abfragen dieses Sensors
        self._last_attempt: datetime | None = None
        self._last_failed = False
        self._last_retry: datetime | None = None
        self.last_notified: datetime | None = None
        self.apply_options()

    # Einstellungen ------------------------------------------------------

    @callback
    def apply_options(self) -> bool:
        """Übernimmt die Optionen. True, wenn sich der Abstand geändert hat."""
        options = self.config_entry.options
        self.kind: str = options.get(CONF_KIND, KIND_TANK)
        gas = self.kind == KIND_GAS
        self.capacity: float = options.get(
            CONF_TANK_CAPACITY, DEFAULT_GAS_CAPACITY if gas else DEFAULT_TANK_CAPACITY
        )
        # None: kein brauchbarer Abgleich, also weder Menge noch Prozent.
        self.points = calibration.complete(working_points(options))
        interval = timedelta(minutes=options.get(CONF_INTERVAL, DEFAULT_INTERVAL))
        changed = interval != self.update_interval
        self.update_interval = interval
        self._max_age = max(MIN_MAX_AGE, 2 * interval + timedelta(minutes=15))
        return changed

    # Werte --------------------------------------------------------------

    @property
    def percent(self) -> float | None:
        """Füllstand in Prozent."""
        if self.points is None:
            return None
        return round(calibration.promille(self.points, self.data.raw) / 10, 1)

    @property
    def amount(self) -> float | None:
        """Menge im Tank in Litern bzw. Gas in der Flasche in kg."""
        if self.points is None:
            return None
        level = calibration.promille(self.points, self.data.raw)
        return round(level * self.capacity / 1000, 1)

    # Abfragen -----------------------------------------------------------

    @callback
    def async_heard(
        self,
        info: bluetooth.BluetoothServiceInfoBleak,
        change: bluetooth.BluetoothChange,
    ) -> None:
        """Der Sensor ist zu hören: nach einem Fehlschlag gleich neu versuchen."""
        if not self._last_failed or self._last_attempt is None or self._pending:
            return
        now = dt_util.utcnow()
        if now - self._last_attempt < RETRY_GAP:
            return
        # Höchstens ein zusätzlicher Versuch je Intervall: sonst hielte ein
        # Sensor, der immer scheitert, seine einzige Verbindung dauernd belegt.
        if self._last_retry and now - self._last_retry < self.update_interval:
            return
        self._last_retry = now
        self._last_failed = False
        self.config_entry.async_create_background_task(
            self.hass, self.async_request_refresh(), f"{self.name} Neuversuch"
        )

    async def _async_update_data(self) -> Measurement:
        try:
            return await self._measure()
        except UpdateFailed as err:
            # Ein einzelner Fehlschlag macht den letzten Wert nicht ungültig.
            if self.data and dt_util.utcnow() - self.data.time < self._max_age:
                _LOGGER.debug("%s: %s; letzter Wert gilt weiter", self.name, err)
                return self.data
            raise

    async def async_measure(self) -> Measurement:
        """Misst sofort, für den Abgleich. Löst UpdateFailed aus."""
        measurement = await self._measure()
        self.async_set_updated_data(measurement)
        if not measurement.fresh:
            raise UpdateFailed("Keine neue Messung vom Sensor")
        return measurement

    async def _measure(self) -> Measurement:
        """Eine Abfrage als Aufgabe des Eintrags, damit Entladen sie abbricht."""
        self._pending += 1
        task = self.config_entry.async_create_background_task(
            self.hass, self._locked_query(), f"{self.name} Abfrage"
        )
        try:
            await asyncio.wait({task})
        except asyncio.CancelledError:
            # Auch beim Schließen des Dialogs; ein zweites cancel() würde das
            # Trennen unterbrechen.
            if not task.cancelling():
                task.cancel()
            await asyncio.wait({task})
            if not task.cancelled():
                task.exception()  # abgeholt, der Abbruch geht vor
            raise
        finally:
            self._pending -= 1
        if task.cancelled():
            raise UpdateFailed("Abfrage abgebrochen")
        return task.result()

    async def _locked_query(self) -> Measurement:
        async with self._lock:
            self._last_attempt = dt_util.utcnow()
            self._last_failed = True
            raw, fresh = await self._query()
            self._last_failed = False
            now = dt_util.utcnow()
            if fresh:
                self.last_notified = now
            return Measurement(raw, now, fresh)

    async def _query(self) -> tuple[int, bool]:
        """Verbinden, Wert holen, trennen."""
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.mac, connectable=True
        )
        if device is None:
            raise UpdateFailed("Sensor nicht zu hören (12 V an, in Reichweite?)")

        loop = asyncio.get_running_loop()
        start = loop.time()
        client: BleakClientWithServiceCache | None = None
        latest: int | None = None  # letzte Meldung nach dem Weckbefehl
        woken = accepted = False
        notified = asyncio.Event()
        disconnected = asyncio.Event()
        invalid = False

        def accept(data: bytes | bytearray, source: str) -> int | None:
            nonlocal invalid
            values = decode_payload(data)
            _LOGGER.debug("%s: %s %s = %s", self.name, source, data.hex(), values)
            if values is None:
                invalid = True
                return None
            return values[0]

        def on_notify(_: object, data: bytearray) -> None:
            nonlocal latest
            if not woken:
                accept(data, "gemeldet vor dem Weckbefehl (zählt nicht)")
                return
            raw = accept(data, "gemeldet nach dem Weckbefehl")
            if raw is not None:
                latest = raw
                notified.set()

        read: int | None = None

        async def read_stored(client: BleakClientWithServiceCache) -> None:
            nonlocal read
            try:
                async with asyncio.timeout(READ_TIMEOUT):
                    read = accept(
                        await client.read_gatt_char(CHAR_LEVEL_UUID), "gelesen"
                    )
            except BLE_ERRORS as err:
                _LOGGER.debug("%s: Lesen: %s", self.name, redact(repr(err)))

        reading: asyncio.Task[None] | None = None
        try:
            try:
                async with asyncio.timeout_at(start + CONNECT_TIMEOUT):
                    client = await establish_connection(
                        BleakClientWithServiceCache,
                        device,
                        self.name,
                        disconnected_callback=lambda _: disconnected.set(),
                        max_attempts=2,
                    )
                    self._log_characteristics(client)
                    command = self._command_channel(client)
                    await client.start_notify(CHAR_LEVEL_UUID, on_notify)
            except BLE_ERRORS as err:
                raise UpdateFailed(
                    f"Keine Verbindung (App noch verbunden?): {redact(repr(err))}"
                ) from None

            # Ab hier gilt notfalls der gelesene Wert.
            try:
                async with asyncio.timeout_at(start + QUERY_TIMEOUT):
                    # Das Lesen läuft nebenher: hängt es, geht der Weckbefehl
                    # trotzdem raus.
                    reading = asyncio.create_task(read_stored(client))
                    await asyncio.sleep(WAKE_DELAY)
                    woken = True
                    try:
                        await client.write_gatt_char(
                            command,
                            WAKE_COMMAND,
                            response="write" in command.properties,
                        )
                        accepted = True
                    except BLE_ERRORS as err:
                        raise UpdateFailed(
                            f"Weckbefehl nicht angenommen: {redact(repr(err))}"
                        ) from None
                    await self._first(notified, disconnected)
                    if latest is None:
                        await reading
            except BLE_ERRORS as err:
                _LOGGER.debug("%s: keine Meldung: %s", self.name, redact(repr(err)))
        finally:
            if reading is not None:
                reading.cancel()
            if client is not None:
                await self._disconnect(client)

        # Ohne angenommenen Befehl gilt auch der gelesene Wert nicht.
        if not accepted:
            raise UpdateFailed("Weckbefehl nicht angenommen")
        raw = read if latest is None else latest
        if raw is None:
            raise UpdateFailed(
                "Ungültige Daten vom Sensor" if invalid else "Keine Daten vom Sensor"
            )
        if raw == NO_VALUE:
            raise UpdateFailed("Der Sensor hat keinen Messwert")
        return raw, latest is not None

    def _log_characteristics(self, client: BleakClientWithServiceCache) -> None:
        """Für Fehlerberichte: was der Sensor tatsächlich anbietet."""
        service = client.services.get_service(SERVICE_UUID)
        if service is None:
            _LOGGER.debug("%s: Dienst %s fehlt", self.name, SERVICE_UUID)
            return
        for char in service.characteristics:
            _LOGGER.debug(
                "%s: Merkmal %s: %s",
                self.name,
                char.uuid,
                ",".join(char.properties),
            )

    def _command_channel(
        self, client: BleakClientWithServiceCache
    ) -> BleakGATTCharacteristic:
        """Der Befehlskanal, aber nur, wenn das Gerät so gebaut ist wie erwartet.

        Geschrieben wird nur dorthin, nie in den Messwert. Fehlt etwas, wird gar
        nichts geschrieben.
        """
        service = client.services.get_service(SERVICE_UUID)
        level = command = None
        if service is not None:
            level = service.get_characteristic(CHAR_LEVEL_UUID)
            command = service.get_characteristic(CHAR_COMMAND_UUID)
        if (
            level is None
            or "notify" not in level.properties
            or command is None
            or not {"write", "write-without-response"} & set(command.properties)
        ):
            _LOGGER.warning(
                "%s: Die Bluetooth-Merkmale sehen anders aus als erwartet; es wurde "
                "nichts geschrieben. Bitte mit Debug-Log im Projekt melden",
                self.name,
            )
            raise UpdateFailed("Unerwartete Merkmale; nichts geschrieben")
        return command

    @staticmethod
    async def _first(notified: asyncio.Event, disconnected: asyncio.Event) -> None:
        """Wartet auf eine Meldung oder das Ende der Verbindung."""
        waits = {
            asyncio.ensure_future(notified.wait()),
            asyncio.ensure_future(disconnected.wait()),
        }
        try:
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for wait in waits:
                wait.cancel()

    async def _disconnect(self, client: BleakClientWithServiceCache) -> None:
        try:
            async with asyncio.timeout(DISCONNECT_TIMEOUT):
                await client.disconnect()
        except BLE_ERRORS as err:
            _LOGGER.debug("%s: Trennen: %s", self.name, redact(repr(err)))
