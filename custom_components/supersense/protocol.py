"""Decoder für den Messwert des SuperSense.

Acht Bytes, vier Werte zu je vier BCD-Ziffern: 0x04 0x27 ist 427, nicht 1063.
Nur der erste Wert ist gesichert: der Rohwert des Füllstands. Er ist keine
Menge; Prozent und Liter ergeben sich erst aus dem Tankabgleich
(calibration.py). Was die übrigen drei Werte bedeuten, ist nicht belegt; sie
stehen deshalb nur im Debug-Log.
"""

from __future__ import annotations

PAYLOAD_LENGTH = 8
NO_VALUE = 9999


def decode_payload(data: bytes | bytearray) -> tuple[int, int, int, int] | None:
    """Liefert die vier Werte oder None bei falscher Länge oder Ziffer über 9."""
    if len(data) != PAYLOAD_LENGTH:
        return None
    digits = bytes(data).hex()
    if not digits.isdecimal():
        return None
    first, second, third, fourth = (int(digits[i : i + 4]) for i in range(0, 16, 4))
    return first, second, third, fourth
