# SuperSense für Home Assistant

> **Beta.** Ein Tester hat 2.0.0b1 an echten Sensoren bestätigt; der Autor selbst
> hat die Integration nicht am echten Sensor getestet. Die Gasflaschen aus
> 2.0.0b2 sind nur mit einem vorgespielten Sensor geprüft. Rückmeldungen bitte in
> [Issue #1](https://github.com/adahmen/supersense-homeassistant/issues/1).

Zeigt in Home Assistant den Füllstand eines Tanks oder die Gasmenge einer Flasche
an, gemessen mit einem SuperSense-Sensor bzw. einer SuperSense-Gaswaage. Die
Integration fragt den Sensor direkt über Bluetooth ab, ohne Hub, ESP32 oder
Cloud. Dieses Projekt ist unabhängig vom Hersteller; das Protokoll stammt aus
einer Analyse der SuperSense-App.

## Teststand

- **Am echten Sensor (ein Tester, 2.0.0b1, Home Assistant 2026.12.3):** zwei
  Tanksensoren und zwei Gaswaagen liefern Werte, die Meldungen nach dem
  Weckbefehl kommen an, der Abgleich funktioniert.
- **In einem laufenden Home Assistant 2026.12.3 mit vorgespieltem Sensor
  ausprobiert (2.0.0b2):** Update von 2.0.0b1, Wechsel der Art, Abgleich in zwei
  Schritten, Neustarts, Einrichtung.
- **Nicht bestätigt:** die Neuerungen von 2.0.0b2 am echten Sensor, der Update-Weg
  über HACS bzw. Marketplace, der Umstieg von 1.0 am echten System (der Tester hat
  neu installiert) und das Laden der Datei aus der App.
- **Automatische Tests** mit vorgespieltem Sensor: Home Assistant **2026.10.4** und
  **2024.12.0**.

| Modell | Protokoll |
|---|---|
| SuperSense Laser Pro | von Dritten an diesem Modell bestätigt ([brewie12/supersense-laser-pro-ha](https://github.com/brewie12/supersense-laser-pro-ha)) |
| Schlauchsensor mit eigenem Bluetooth, SuperSense Solid, SuperSense Laser | nicht belegt |

## Voraussetzungen

- Home Assistant ab 2024.12 mit eingerichteter Bluetooth-Integration
- SuperSense bzw. Gaswaage mit eigenem Bluetooth, mit 12 V versorgt und in
  Reichweite. Der Rohwert muss mit dem Füllstand steigen.
- **SuperSense-App geschlossen:** Der Sensor nimmt nur einen Teilnehmer an.

## Installation

**Home Assistant ab 2026.11** (HACS heißt dort „Marketplace“):
**Einstellungen → Marketplace → Add from link**, unter **GitHub link**
`https://github.com/adahmen/supersense-homeassistant` eintragen, **Add**, dann auf
der Seite **Install**. Der Marketplace verlangt dafür eine Verbindung zu GitHub.

**Bis 2026.10** (HACS): Menü oben rechts → **Benutzerdefinierte Repositories** →
dieselbe Adresse, Typ **Integration**, dann herunterladen.

Danach Home Assistant neu starten.

Von Hand: den Ordner `custom_components/supersense` nach
`/config/custom_components/` kopieren und neu starten.

## Update

Die eingerichteten Sensoren bleiben erhalten, samt Namen und Verlauf. **Nicht**
löschen und neu anlegen. Vorher ein Backup machen. Das gilt für 1.0 und für
2.0.0b1. Die Schritte über HACS bzw. Marketplace sind nicht ausprobiert.

1. Das Update auf 2.0.0b2 unter **Einstellungen → Updates** installieren. Wird
   noch keines angeboten: in HACS bzw. im Marketplace (ab 2026.11) SuperSense
   öffnen, dabei wird der Stand neu geladen.
2. Home Assistant neu starten.

Kontrolle: Unter **Einstellungen → Geräte & Dienste → SuperSense** steht Version
2.0.0b2. Alle vorhandenen Einträge sind danach **Tank**.

## Tank oder Gasflasche

Beim Einrichten wird nach Name und **Art** gefragt, danach nach der Größe: beim
**Tank** in Litern (Vorgabe 100), bei der **Gasflasche** die Füllmenge in kg
(Vorgabe 11).

Die Art lässt sich später unter **Konfigurieren → Art des Sensors** ändern.
Größe und gespeicherte Stützpunkte bleiben dabei erhalten. Wer eine Gaswaage
bisher als Tank mit Größe 11 abgeglichen hat, sieht nach dem Wechsel sofort kg.

Nach dem Wechsel zur Gasflasche vor dem Abgleich unter **Konfigurieren →
Füllmenge und Messabstand** die Füllmenge prüfen, z. B. 11 kg.

**Beim Wechsel ändert sich eine Entität:** „Füllstand“ (L) wird entfernt und
„Gasmenge“ (kg) angelegt, oder umgekehrt. Dashboards und Automationen, die die
alte nutzen, müssen umgestellt werden.

## Gasflaschen abgleichen

Ohne eigenen Abgleich zeigt eine Gasflasche weder kg noch Prozent, nur den
Rohwert.

- **Leer** ist 0 kg, **voll** ist die Füllmenge. Das Gewicht der Flasche steckt
  schon im Rohwert.
- **Jede Waage einzeln** abgleichen.
- Beide Punkte sind nötig. Sie können Wochen auseinanderliegen: **Konfigurieren →
  Flasche abgleichen**, wenn die leere Flasche auf der Waage steht, und später
  wieder mit der vollen. Die Menge geht in Schritten von 0,1 kg.
- Die Tankvorgaben (0 und 2475) zählen bei Gasflaschen nicht. Was bei der Art
  Gasflasche selbst gesetzt wird, zählt immer.
- Beobachtung eines Testers, nicht allgemein belegt: Eine leere Flasche zeigt
  etwa 300 statt 0, und zwei gleiche 11-kg-Flaschen haben verschiedene Vollwerte.
  Der Rohwert entspricht etwa dem Analogausgang in Millivolt.

Die Datei aus der SuperSense-App wird bei Gasflaschen nur in kg übernommen, bei
Tanks nur in Litern. **Annahme:** Wie die App kg in der Datei schreibt, ist nicht
belegt; akzeptiert werden `kg`, `kilogram` und `kilograms`.

## Tank abgleichen

Der Sensor liefert einen Rohwert, keine Liter. In den Einstellungen der
Integration gibt es drei Wege:

| Weg | Vorgehen |
|---|---|
| Tank abgleichen | Tank auf eine bekannte Menge bringen und sie angeben; es wird neu gemessen. |
| Datei aus der SuperSense-App laden | In der App die Einstellungen als `.cwsettings` sichern und hier wählen. |
| Rohwerte eintragen | Rohwerte für 0, 20, 40, 60, 80 und 100 % von Hand. Punkte dazwischen (etwa 50 %) bleiben erhalten, außer man nimmt den Haken heraus. |

Zwischen den Punkten wird gerade gerechnet, außerhalb auf leer bzw. voll
begrenzt. Für alle Modelle gilt:

- **Leer und voll immer selbst abgleichen.** Der Rohwert bei leerem Tank ist nicht
  unbedingt 0 (am Laser Pro von brewie12 etwa 200), und auch die Vorgabe leer 0 /
  voll 2475 passt nicht zu jedem Sensor. Bis dahin sind Liter und Prozent nur
  grob.
- Die Menge steigt nur bei gleichmäßig geformten Tanks linear mit der Höhe. Bei
  anderen braucht es Stützpunkte zwischen leer und voll.

## Debug-Log

**Einstellungen → Geräte & Dienste → SuperSense → „Debug-Protokollierung
aktivieren“**, eine Weile laufen lassen (mindestens eine Abfrage), dann wieder
deaktivieren; die Datei wird zum Herunterladen angeboten. Bluetooth-Adressen
entfernt die Integration aus ihren eigenen Zeilen; vor dem Weitergeben trotzdem
ansehen.

## Sensoren

| Sensor | Einheit | |
|---|---|---|
| Füllstand | L | nur Tank |
| Gasmenge | kg | nur Gasflasche |
| Füllstand Prozent | % | |
| Letzte Messung | Zeitpunkt | Diagnose |
| Rohwert | | Diagnose, beim Tank zunächst deaktiviert |

## Verhalten

- Gemessen wird alle 15 Minuten, einstellbar von 5 bis 240. Dazwischen ist die
  Verbindung frei, etwa für die App.
- Bei mehreren Sensoren wird immer nur einer abgefragt, die anderen warten. Eine
  Abfrage dauert höchstens etwa 80 s.
- Als neue Messung zählt, was der Sensor nach dem Befehl meldet. Bleibt die
  Meldung aus, wird der gespeicherte Wert angezeigt; „Letzte Messung“ ändert sich
  dann nicht.
- Scheitern Abfragen, gilt der letzte Wert noch mindestens 2 Stunden
  15 Minuten. Danach sind die Sensoren nicht verfügbar.
- Ist der Sensor nach einem Fehlschlag wieder zu hören, gibt es höchstens einen
  zusätzlichen Versuch je Messabstand.
- Passen die Bluetooth-Merkmale nicht zum erwarteten Aufbau, wird nichts
  geschrieben und eine Warnung protokolliert.

## Umstieg von 1.0

Die Einträge werden Tanks, die Tankgröße bleibt erhalten. Der Temperatursensor
entfällt, weil nicht belegt ist, dass der Sensor eine Temperatur liefert.
„Füllstand Rohwert“ hieß fälschlich Milliliter und hat jetzt keine Einheit. Bitte
den Tank abgleichen.

## Protokoll

| | UUID |
|---|---|
| Dienst | `a0eeb190-6b2a-45fb-966e-d8e49323691f` |
| Messwert: lesen und abonnieren, **nie schreiben** | `8215dd0f-cc20-4d2a-8b64-73907ec4bd16` |
| Befehle: `0e 01 02 03 04 05 06` stößt eine Messung an | `8d81b2f7-e56f-44bf-94ee-94083f5ea6d7` |

Der Messwert hat 8 Bytes: vier Werte zu je vier BCD-Ziffern. Der erste ist der
Rohwert, 9999 heißt „kein Messwert“. Die übrigen verwendet die Integration nicht;
sie stehen nur im Debug-Log.

## Entwicklung

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest
```

In einer frischen Umgebung fehlen noch die Pakete der Bluetooth-Komponenten von
Home Assistant, siehe [docs/offene-punkte.md](docs/offene-punkte.md).
