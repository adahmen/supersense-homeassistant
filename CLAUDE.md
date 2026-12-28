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
- Beobachtung dieses Testers: Rohwert etwa Analogausgang in Millivolt.
- 2.0.0b2 in einem laufenden Home Assistant 2026.12.3 mit vorgespieltem Sensor
  ausprobiert: Update von 2.0.0b1, Wechsel der Art, Abgleich in zwei Schritten,
  Neustarts, Einrichtung.
- Nicht bestätigt: die Neuerungen aus 2.0.0b2 am echten Sensor; Update über HACS
  bzw. Marketplace; Umstieg von 1.0 am echten System.
- Rollen der Merkmale und Weckbefehl: auch von Dritten an einem Modell (Laser Pro)
  bestätigt, siehe README.
- Angenommen: Verhalten weiterer Modelle; wie schnell die Meldung kommt; Aufbau
  der `.cwsettings`-Datei, insbesondere die Schreibweise von kg.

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
