# Offene Punkte nach 2.0.0b1

## Bedienung

- **Rohwerte eintragen** zeigt nur die 20-%-Stufen. Speichern verwirft Stützpunkte
  dazwischen (etwa 50 %), auch wenn nichts geändert wurde. Vorher warnen oder die
  Punkte erhalten.

## Datei aus der SuperSense-App

- Werte auf `.5` werden zur geraden Zahl gerundet statt aufgerundet.
- Eine Tankgröße als Text (`"100"`) wird abgelehnt.
- `sensor_number` als `1.0` wird nicht als erster Sensor erkannt.

## Testumgebung

- `requirements_test.txt` reicht in einer frischen Umgebung nicht: Es fehlen die
  Pakete der Bluetooth-Komponenten (u. a. `aiousbwatcher`, `serialx`, `dbus-fast`).
  Versionen sind nicht festgelegt.
- Automatische Tests laufen mit 2026.10.4 und 2024.12.0. Mit 2026.12.3 wurde
  stattdessen in einem laufenden Home Assistant mit vorgespieltem Sensor
  ausprobiert (Umstieg von 1.0, Messwerte, Einrichtung, Einstellungsdialoge).
- Nicht am echten Sensor getestet; der Update-Weg über HACS bzw. Marketplace ist
  nicht ausprobiert.

## Lücken in den Tests

Der vorgespielte Sensor enthält dieselben Annahmen wie der Code (Format, Rollen
der Merkmale, Meldung direkt nach dem Weckbefehl). Nicht bemerkt würden:

- fehlende 1 s Abstand vor dem Weckbefehl,
- fehlende Zeitgrenze beim Verbinden,
- ein Bluetooth-Rückruf ohne Adressfilter,
- eine erste Abfrage, die den Start blockiert,
- eine fehlende Größengrenze beim Dateiimport,
- ein fehlender Eintrag `SSBT*` im Manifest.

## Umstieg von 1.0

- „Füllstand Rohwert“ hatte die Einheit ml. Wer den Sensor aktiviert hatte,
  bekommt vermutlich einen Hinweis zur Langzeitstatistik.
