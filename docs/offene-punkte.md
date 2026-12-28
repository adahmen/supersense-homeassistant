# Offene Punkte nach 2.0.0b2

## Gasflaschen

- Nach nur einem Abgleichpunkt sagt kein Hinweis, dass der zweite noch fehlt; das
  steht nur im Text des Dialogs.
- Beim Wechsel der Art sind die Sensoren bis zur nächsten Abfrage (bis etwa 80 s)
  nicht verfügbar.
- Die Schreibweise von kg in der Datei der App ist nicht belegt.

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
- 2.0.0b2 wurde zusätzlich in einem laufenden Home Assistant 2026.12.3 mit
  vorgespieltem Sensor ausprobiert (Update von 2.0.0b1, Wechsel der Art, Abgleich
  in zwei Schritten, Neustarts, Einrichtung). Am echten Sensor sind die
  Neuerungen nicht bestätigt, der Update-Weg über HACS bzw. Marketplace auch
  nicht.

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

- Am echten System nicht bestätigt.
- „Füllstand Rohwert“ hatte die Einheit ml. Wer den Sensor aktiviert hatte,
  bekommt vermutlich einen Hinweis zur Langzeitstatistik.
