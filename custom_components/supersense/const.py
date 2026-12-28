"""Konstanten für die SuperSense Integration."""

from datetime import timedelta

DOMAIN = "supersense"

SERVICE_UUID = "a0eeb190-6b2a-45fb-966e-d8e49323691f"
# Gespeicherter Messwert: nur lesen und abonnieren, NIE schreiben.
CHAR_LEVEL_UUID = "8215dd0f-cc20-4d2a-8b64-73907ec4bd16"
# Befehlskanal: nur hierhin wird geschrieben, und nur WAKE_COMMAND.
CHAR_COMMAND_UUID = "8d81b2f7-e56f-44bf-94ee-94083f5ea6d7"
WAKE_COMMAND = bytes([0x0E, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06])

# Der Gerätename beginnt so, z. B. "SSBT1A2B".
NAME_PREFIX = "SSBT"

# Zeitgrenzen einer Abfrage in Sekunden, beide ab ihrem Start.
CONNECT_TIMEOUT = 15.0  # bis verbunden und abonniert
QUERY_TIMEOUT = 75.0  # die ganze Abfrage
WAKE_DELAY = 1.0  # Weckbefehl so lange nach dem Verbinden
READ_TIMEOUT = 10.0  # Lesen des gespeicherten Werts
DISCONNECT_TIMEOUT = 5.0

# So lange gilt ein Messwert mindestens, auch wenn Abfragen scheitern.
MIN_MAX_AGE = timedelta(hours=2, minutes=15)
# Ist der Sensor nach einem Fehlschlag wieder zu hören: frühestens nach
RETRY_GAP = timedelta(seconds=60)

CONF_TANK_CAPACITY = "tank_capacity"
CONF_INTERVAL = "interval"
CONF_CALIBRATION = "calibration"
CONF_KIND = "kind"
# Punkte, die der Nutzer bei der Art Gasflasche selbst gesetzt hat.
CONF_GAS_SET = "gas_set"

KIND_TANK, KIND_GAS = "tank", "gas"

DEFAULT_NAME = "SuperSense"
DEFAULT_TANK_CAPACITY = 100  # Liter
MIN_TANK_CAPACITY, MAX_TANK_CAPACITY = 1, 10000
DEFAULT_GAS_CAPACITY = 11  # kg Füllmenge
MIN_GAS_CAPACITY = 0.5
DEFAULT_INTERVAL = 15  # Minuten
MIN_INTERVAL, MAX_INTERVAL = 5, 240
