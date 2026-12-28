# Testliste am echten Sensor (2.0.0b2)

Adressen, Gerätenamen und Messwerte lokal notieren, nicht ins Repo.

Von einem Tester mit 2.0.0b1 bereits bestätigt: Werte von zwei Tanksensoren und
zwei Gaswaagen, Meldungen nach dem Weckbefehl, Abgleich.

## 1. Umstieg

- [ ] Update von 1.0 über HACS bzw. Marketplace: Stimmen die Schritte im README?
  Bleiben Namen und Verlauf erhalten? Sind alle Einträge „Tank“?
- [ ] Update von 2.0.0b1: Bleiben Werte, Abgleich und Verlauf?

## 2. Gasflaschen

- [ ] Eine als Tank abgeglichene Waage auf „Gasflasche“ stellen: Stimmen kg und
  Prozent sofort? Ist „Füllstand“ (L) weg?
- [ ] Waage ohne Abgleich: „unbekannt“ bei kg und Prozent, Rohwert sichtbar?
- [ ] Leer abgleichen, später voll: Erscheinen kg erst danach, und stimmen sie?
- [ ] Datei aus der App mit einer Gaswaage laden: Wie steht die Einheit darin?

## 3. Störungen

- [ ] 12 V aus: Was steht im Log, was zeigen die Sensoren nach gut 2 Stunden?
  Danach wieder an: Kommt der Wert von selbst?
- [ ] App verbunden lassen: Scheitert die Abfrage sauber, mit höchstens einem
  Zusatzversuch je Messabstand?
- [ ] Nach einer Abfrage: Lässt sich die SuperSense-App wieder verbinden?
- [ ] Integration während einer Abfrage neu laden: Fehler im Log?

## 4. Noch offen aus 2.0.0b1

- [ ] Wie viele Sekunden nach dem Weckbefehl kommt die Meldung?
- [ ] Welche Merkmale und Eigenschaften nennt das Debug-Log?
- [ ] Weicht ein nur „gelesener“ Wert von der Meldung ab?
