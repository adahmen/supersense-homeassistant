# SuperSense für Home Assistant

Custom Integration, die den Füllstandssensor SuperSense direkt über Bluetooth
abfragt, für Tanks (L) und Gasflaschen (kg). Stand: 2.0.0b2.

## Regeln

- **In `8215dd0f-cc20-4d2a-8b64-73907ec4bd16` (gespeicherter Messwert) wird nie
  geschrieben.** Geschrieben wird nur der Weckbefehl an `8d81b2f7-…`, und nur wenn
  die Merkmale zum erwarteten Aufbau passen.
- Kein Push, kein Merge und kein Release ohne ausdrückliches OK.
- `main` ist der veröffentlichte Stand. Unfertiges bleibt auf einem Branch.
- Keine echten Adressen, Gerätenamen oder Messwerte ins Repo.
- Immer kennzeichnen, was belegt und was angenommen ist.
- Issue #1 kommentiert und schließt nur der Autor.

## Stand der Belege

- Von einem Tester an echten Sensoren bestätigt (2.0.0b1, Home Assistant
  2026.12.3): zwei Tanksensoren und zwei Gaswaagen liefern Werte, Meldungen nach
  dem Weckbefehl kommen an, der Abgleich funktioniert.
- Von einem Tester an echten Sensoren bestätigt (2.0.0b2, Home Assistant
  2026.12.3): Update von 2.0.0b1 wird direkt angeboten, Werte und Abgleich aller
  vier Sensoren bleiben; zwei Gaswaagen auf „Gasflasche“ umgestellt, kg nach der
  nächsten Messung, Liter entfernt; Apps verbinden sich bei laufendem Home
  Assistant.
- Modelle: Solid von einem Tester bestätigt. Ein älterer Tanksensor liefert
  Werte; dass er ein SuperSense Pro ist, ist nur vermutet. Pro und Laser Pro sind
  verschiedene Modelle.
- Die Einheit „kg“ ist in einer `.cwsettings`-Datei aus der DigiCamper-App belegt.
- Beobachtungen dieses Testers: Rohwert etwa Analogausgang in Millivolt; Solid
  höchstens 2500; unterste Liter je nach Einbau nicht messbar; Tank mit
  knapp 100 L und 20-%-Schritten zwischen 20 und 80 L etwa 1 L genau; Gaswaage
  schwankt an einem Tag um gut 1 kg.
- 2.0.0b2 in einem laufenden Home Assistant 2026.12.3 mit vorgespieltem Sensor
  ausprobiert: Update von 2.0.0b1, Wechsel der Art, Abgleich in zwei Schritten,
  Neustarts, Einrichtung.
- Nicht bestätigt: Umstieg von 1.0 am echten System; Import der Datei.
- Rollen der Merkmale und Weckbefehl: auch von Dritten an einem Modell (Laser Pro)
  bestätigt, siehe README.
- Angenommen: Verhalten weiterer Modelle; wie schnell die Meldung kommt; Aufbau
  der `.cwsettings`-Datei.

## Testen

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest
```

In einer frischen Umgebung fehlen die Pakete der Bluetooth-Komponenten: die
`requirements` aus den Manifesten von `bluetooth`, `bluetooth_adapters`, `usb`
und `file_upload` des installierten Home Assistant nachinstallieren.

Tests mit `freezer`: kein `asyncio.sleep` mit Wartezeit, die Uhr der
Ereignisschleife steht mit.

## Aufbau

| Pfad | Inhalt |
|---|---|
| `custom_components/supersense/coordinator.py` | Abfrage: verbinden, prüfen, wecken, trennen; eine Sperre für alle Sensoren |
| `…/protocol.py`, `…/const.py` | Decoder, UUIDs, Zeitgrenzen |
| `…/calibration.py` | Abgleich (Tank und Gasflasche) und Datei der App |
| `…/config_flow.py` | Einrichtung und Einstellungen |
| `…/__init__.py` | Start, Entladen, Migration von 1.0 |
| `tests/` | alles gegen einen vorgespielten Sensor |
| `docs/offene-punkte.md` | Verschobenes |
| `docs/testliste-wohnmobil.md` | Test am echten Sensor |

## Offen: Test am echten Sensor

Siehe `docs/testliste-wohnmobil.md`.
