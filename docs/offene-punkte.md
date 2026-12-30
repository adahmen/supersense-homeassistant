# Offene Punkte nach 2.0.0b2

## Für 2.0.0b3

- Import-Dialog für Tank und Gasflasche (de und en): den Weg in der SuperSense-App
  nennen (Einstellungen → Füllstände → Export) und die DigiCamper-App als weitere
  Quelle. Den Annahme-Kommentar in `calibration.py` (`evaluate_entry`) entfernen,
  „kg“ ist belegt.
- Dialogtexte (de und en) sagen, die App müsse geschlossen sein. Richtig ist: Sie
  darf nur nicht verbunden sein, während gemessen wird.
- Import einer Gas-Datei ohne `calibrated_levels`: melden, dass nur die Füllmenge
  übernommen wurde.
- Zurückgestellt: Gaswaage aus `tara_weight` und `calibrated_weight` berechnen
  (Rohwert / 2500 * `calibrated_weight` - `tara_weight`). Die Formel passt zur
  DigiCamper-App, widerspricht aber dem Abgleich des Testers um rund 2 kg. Erst
  nach einer Kontrollwägung entscheiden.

## Gasflaschen

- Nach nur einem Abgleichpunkt sagt kein Hinweis, dass der zweite noch fehlt; das
  steht nur im Text des Dialogs.
- Beim Wechsel der Art sind die Sensoren bis zur nächsten Abfrage (bis etwa 80 s)
  nicht verfügbar.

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
  in zwei Schritten, Neustarts, Einrichtung). Was davon am echten Sensor
  bestätigt ist, steht im README unter „Teststand“.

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
