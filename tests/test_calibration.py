"""Decoder, Tankabgleich und Datei der App."""

import json

import pytest

from custom_components.supersense import calibration as cal
from custom_components.supersense.calibration import CalibrationError
from custom_components.supersense.protocol import decode_payload


def test_decode():
    assert decode_payload(bytes.fromhex("0427021599990001")) == (427, 215, 9999, 1)
    for bad in (
        "04270215999900",
        "042702159999000100",
        "0A27021599990001",
        "042F021599990001",
        "04270215999900A1",
    ):
        assert decode_payload(bytes.fromhex(bad)) is None


def test_promille():
    points = [(0, 100), (500, 1100), (1000, 1600)]
    for raw, want in ((0, 0), (100, 0), (600, 250), (1100, 500), (1350, 750), (9998, 1000)):
        assert cal.promille(points, raw) == want


def test_remember():
    points = cal.remember(cal.DEFAULT_POINTS, 0, 100, 50)
    points = cal.remember(points, 100, 100, 2300)
    points = cal.remember(points, 50, 100, 1500)
    assert points == [(0, 50), (500, 1500), (1000, 2300)]
    # Ein naher Punkt wird ersetzt, ein ferner ergänzt.
    assert cal.remember(points, 60, 100, 1600) == [(0, 50), (600, 1600), (1000, 2300)]
    points = cal.remember(points, 20, 100, 800)
    points = cal.remember(points, 35, 100, 1200)
    points = cal.remember(points, 80, 100, 2000)
    assert len(points) == cal.MAX_POINTS
    assert len(cal.remember(points, 65, 100, 1700)) == cal.MAX_POINTS
    with pytest.raises(CalibrationError, match="does_not_fit"):
        cal.remember(points, 80, 100, 900)
    with pytest.raises(CalibrationError, match="litres_range"):
        cal.remember(points, 101, 100, 900)


def app_entry(**changes):
    return {
        "device_name": "SSBT1A2B",
        "sensor_number": 1,
        "capacity_value": 100,
        "capacity_unit": "liters",
        "is_inverted_value": False,
        "calibrated_levels": {"0": 0, "20": 1400, "40": 1760, "100": 2480},
    } | changes


def test_app_file():
    assert cal.evaluate_entry(app_entry()) == (
        100,
        [(0, 0), (200, 1400), (400, 1760), (1000, 2480)],
    )
    assert cal.evaluate_entry(app_entry(capacity_unit="L", capacity_value=92))[0] == 92
    assert cal.evaluate_entry(app_entry(calibrated_levels=None)) == (100, None)


@pytest.mark.parametrize(
    ("changes", "key"),
    [
        ({"capacity_unit": "gallons"}, "file_unit"),
        ({"capacity_unit": None}, "file_unit"),
        ({"is_inverted_value": True}, "file_inverted"),
        ({"capacity_value": 0}, "file_capacity"),
        ({"capacity_value": "viel"}, "file_capacity"),
        ({"calibrated_levels": {"0": 0, "25": 1, "100": 2}}, "file_steps"),
        ({"calibrated_levels": [0, 1]}, "file_steps"),
        ({"calibrated_levels": {"0": "12", "100": 20}}, "points_raw"),
        ({"calibrated_levels": {"0": 0, "100": 9999}}, "points_raw"),
        ({"calibrated_levels": {"0": 5, "20": 4, "100": 20}}, "points_raw"),
        ({"calibrated_levels": {"0": 5}}, "points_ends"),
    ],
)
def test_app_file_rejected(changes, key):
    with pytest.raises(CalibrationError) as err:
        cal.evaluate_entry(app_entry(**changes))
    assert err.value.key == key


def test_app_file_entries():
    for text in ("", "kein JSON", "{}", "null", '{"configurations": 3}', '{"configurations": []}'):
        with pytest.raises(CalibrationError):
            cal.read_app_file(text)
    entries = [app_entry(device_name="SSBT0000"), app_entry(sensor_number=2), app_entry()]
    assert cal.read_app_file(json.dumps({"configurations": entries})) == entries
    assert cal.pick_entry(entries, "SSBT1A2B") == 2
    assert cal.pick_entry(entries, "SSBT9999") is None
    assert cal.pick_entry(entries[:1], "SSBT9999") == 0
