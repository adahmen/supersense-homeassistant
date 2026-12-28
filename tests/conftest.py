"""Vorgespielter SuperSense. Namen, Adressen und Rohwerte sind erfunden."""

import asyncio
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from bleak.exc import BleakError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.supersense import const

MAC = "02:00:00:00:1A:2B"
COORDINATOR = "custom_components.supersense.coordinator"


class FakeSensor:
    """Steht für Verbindung und Gerät; streng wie das echte."""

    def __init__(self) -> None:
        self.audible = True
        self.connect_error: Exception | None = None
        self.read = bytes.fromhex("1500999999999999")
        self.notify: bytes | None = bytes.fromhex("1802999999999999")
        self.drop = False
        self.early: list[bytes] = []  # Meldungen schon beim Abonnieren
        self.properties = {
            const.CHAR_LEVEL_UUID: ["read", "notify"],
            const.CHAR_COMMAND_UUID: ["write"],
        }
        self.service = const.SERVICE_UUID
        self.connects = self.disconnects = 0
        self.writes: list[tuple[str, bytes, bool]] = []
        self.services = SimpleNamespace(get_service=self._service)

    def _service(self, uuid):
        if uuid != self.service:
            return None
        chars = [SimpleNamespace(uuid=u, properties=p) for u, p in self.properties.items()]
        return SimpleNamespace(
            characteristics=chars,
            get_characteristic=lambda u: next((c for c in chars if c.uuid == u), None),
        )

    async def establish(self, _cls, _device, _name, disconnected_callback, **_):
        self.connects += 1
        if self.connect_error:
            raise self.connect_error
        self._gone = disconnected_callback
        return self

    async def start_notify(self, uuid, handler):
        assert uuid == const.CHAR_LEVEL_UUID
        self._handler = handler
        for data in self.early:
            handler(None, bytearray(data))

    async def read_gatt_char(self, uuid):
        assert uuid == const.CHAR_LEVEL_UUID
        if self.read is None:
            raise BleakError("lesen")
        return bytearray(self.read)

    async def write_gatt_char(self, char, data, response):
        self.writes.append((char.uuid, bytes(data), response))
        loop = asyncio.get_running_loop()
        notify = self.notify if isinstance(self.notify, list) else [self.notify]
        for data in notify:
            if data is not None:
                loop.call_soon(self._handler, None, bytearray(data))
        if self.drop:
            loop.call_soon(self._gone, self)

    async def disconnect(self):
        self.disconnects += 1


@pytest.fixture(autouse=True)
def _integrations(enable_custom_integrations, mock_bluetooth):
    """Eigene Integration laden, Bluetooth vorspielen."""


@pytest.fixture
def mock_bluetooth(hass):
    hass.config.components.update({"bluetooth", "bluetooth_adapters"})
    with (
        patch("homeassistant.components.bluetooth.async_setup", return_value=True),
        patch("homeassistant.components.bluetooth.async_register_callback") as register,
    ):
        register.return_value = lambda: None
        yield register


@pytest.fixture
def sensor():
    fake = FakeSensor()
    with (
        patch(f"{COORDINATOR}.establish_connection", fake.establish),
        patch(
            f"{COORDINATOR}.bluetooth.async_ble_device_from_address",
            lambda *a, **k: object() if fake.audible else None,
        ),
        patch(f"{COORDINATOR}.WAKE_DELAY", 0),
        patch(f"{COORDINATOR}.QUERY_TIMEOUT", 0.2),
        patch(f"{COORDINATOR}.READ_TIMEOUT", 0.1),
    ):
        yield fake


@pytest.fixture
async def entry(hass, sensor):
    entry = MockConfigEntry(
        domain=const.DOMAIN,
        version=2,
        title="Wasser",
        unique_id=MAC,
        data={"mac": MAC, "name": "SSBT1A2B"},
        options={"tank_capacity": 100},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry
