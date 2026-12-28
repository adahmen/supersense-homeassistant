"""Tankabgleich: Stützpunkte (Füllstand in Promille, Rohwert).

Zwischen den Punkten wird gerade gerechnet, außerhalb auf leer bzw. voll
begrenzt. Dazu das Lesen der Einstellungsdatei aus der SuperSense-App.
"""

from __future__ import annotations

import json
import math
import re
from typing import Any

from .const import MAX_TANK_CAPACITY, MIN_TANK_CAPACITY

type Points = list[tuple[int, int]]

DEFAULT_POINTS: Points = [(0, 0), (1000, 2475)]
MIN_POINTS, MAX_POINTS = 2, 6
RAW_MAX = 9998
NEAR = 100  # Promille: ein so naher Punkt wird ersetzt
STEPS = (0, 20, 40, 60, 80, 100)  # Prozentstufen der SuperSense-App


class CalibrationError(ValueError):
    """Ungültige Werte; key ist der Schlüssel der Fehlermeldung."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


def check(points: Points) -> None:
    """Löst CalibrationError aus, wenn die Punkte nicht brauchbar sind."""
    if not MIN_POINTS <= len(points) <= MAX_POINTS:
        raise CalibrationError("points_ends")
    if points[0][0] != 0 or points[-1][0] != 1000:
        raise CalibrationError("points_ends")
    if any(not 0 <= raw <= RAW_MAX for _, raw in points):
        raise CalibrationError("points_raw")
    for (low, low_raw), (high, high_raw) in zip(points, points[1:]):
        if high <= low or high_raw <= low_raw:
            raise CalibrationError("points_raw")


def promille(points: Points, raw: int) -> float:
    """Füllstand 0..1000 zum Rohwert."""
    if raw <= points[0][1]:
        return points[0][0]
    for (low, low_raw), (high, high_raw) in zip(points, points[1:]):
        if raw <= high_raw:
            return low + (raw - low_raw) * (high - low) / (high_raw - low_raw)
    return points[-1][0]


def remember(points: Points, litres: float, capacity: float, raw: int) -> Points:
    """Merkt sich "bei dieser Menge misst der Sensor raw" und liefert neue Punkte."""
    if capacity <= 0 or not 0 <= litres <= capacity:
        raise CalibrationError("litres_range")
    at = math.floor(litres * 1000 / capacity + 0.5)
    inner = points[1:-1]
    new = list(points)
    if at == 0:
        new[0] = (at, raw)
    elif at == 1000:
        new[-1] = (at, raw)
    else:
        nearest = min(inner, key=lambda p: abs(p[0] - at), default=None)
        if nearest is not None and (
            abs(nearest[0] - at) <= NEAR or len(points) == MAX_POINTS
        ):
            new.remove(nearest)
        new = sorted([*new, (at, raw)])
    try:
        check(new)
    except CalibrationError as err:
        raise CalibrationError("does_not_fit") from err
    return new


def from_steps(values: dict[int, int | None]) -> Points:
    """Punkte aus Rohwerten je Prozentstufe; leere Stufen entfallen."""
    points = [
        (step * 10, int(values[step]))  # type: ignore[arg-type]
        for step in STEPS
        if values.get(step) is not None
    ]
    check(points)
    return points


def read_app_file(text: str) -> list[dict[str, Any]]:
    """Einträge einer .cwsettings-Datei, einer je Sensor."""
    try:
        data = json.loads(text)
    except ValueError as err:
        raise CalibrationError("file_invalid") from err
    entries = data.get("configurations") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise CalibrationError("file_invalid")
    entries = [entry for entry in entries if isinstance(entry, dict)]
    if not entries:
        raise CalibrationError("file_empty")
    return entries


def pick_entry(entries: list[dict[str, Any]], device_name: str) -> int | None:
    """Index des passenden Eintrags oder None: auswählen lassen."""
    found = [
        i
        for i, entry in enumerate(entries)
        if entry.get("device_name") == device_name
        and str(entry.get("sensor_number")) == "1"
    ]
    if len(found) == 1:
        return found[0]
    return 0 if len(entries) == 1 else None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) else None


def evaluate_entry(entry: dict[str, Any]) -> tuple[int, Points | None]:
    """Tankgröße und Punkte; Punkte None, wenn die App keine gespeichert hat."""
    if not re.fullmatch(r"l|lit(er|re)s?", str(entry.get("capacity_unit")), re.I):
        raise CalibrationError("file_unit")
    if entry.get("is_inverted_value") is True:
        raise CalibrationError("file_inverted")
    size = _number(entry.get("capacity_value"))
    if size is None or not MIN_TANK_CAPACITY <= round(size) <= MAX_TANK_CAPACITY:
        raise CalibrationError("file_capacity")
    levels = entry.get("calibrated_levels")
    if levels is None:
        return round(size), None
    if not isinstance(levels, dict) or not set(levels) <= {str(s) for s in STEPS}:
        raise CalibrationError("file_steps")
    values: dict[int, int | None] = {}
    for step in STEPS:
        level = levels.get(str(step))
        if level is None:
            continue
        number = _number(level)
        if number is None:
            raise CalibrationError("points_raw")
        values[step] = round(number)
    return round(size), from_steps(values) if values else None
