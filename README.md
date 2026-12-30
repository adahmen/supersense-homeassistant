# SuperSense für Home Assistant

> **Beta.** Ein Tester hat 2.0.0b2 an echten Sensoren geprüft, auch die
> Gasflaschen; der Autor selbst hat die Integration nicht am echten Sensor
> getestet. Rückmeldungen bitte in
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
- **Am echten Sensor (ein Tester, 2.0.0b2, Home Assistant 2026.12.3):** Das
  Update von 2.0.0b1 wird direkt angeboten, Werte und Abgleich aller vier
  Sensoren bleiben erhalten. Zwei Gaswaagen wurden auf „Gasflasche“ umgestellt,
  kg erscheinen nach der nächsten Messung, die Liter sind weg. Die Apps konnten
  sich verbinden, während Home Assistant lief.
- **In einem laufenden Home Assistant 2026.12.3 mit vorgespieltem Sensor
  ausprobiert (2.0.0b2):** Update von 2.0.0b1, Wechsel der Art, Abgleich in zwei
  Schritten, Neustarts, Einrichtung.
- **Nicht bestätigt:** der Umstieg von 1.0 am echten System (der Tester hat neu
  installiert) und das Laden der Datei aus der App.
- **Automatische Tests** mit vorgespieltem Sensor: Home Assistant **2026.10.4** und
  **2024.12.0**.

| Modell | Protokoll |
|---|---|
| SuperSense Laser Pro | von Dritten an diesem Modell bestätigt ([brewie12/supersense-laser-pro-ha](https://github.com/brewie12/supersense-laser-pro-ha)) |
| SuperSense Solid | von einem Tester bestätigt |
| SuperSense Pro | liefert bei einem Tester Werte; Modell nur vermutet |
| Schlauchsensor mit eigenem Bluetooth, SuperSense Laser | nicht belegt |

## Voraussetzungen

- Home Assistant ab 2024.12 mit eingerichteter Bluetooth-Integration
- SuperSense bzw. Gaswaage mit eigenem Bluetooth, mit 12 V versorgt und in
  Reichweite. Der Rohwert muss mit dem Füllstand steigen.
- **App nicht verbunden, wenn gemessen wird:** Der Sensor nimmt nur einen
  Teilnehmer an. Zwischen den Messungen kann sich die App verbinden.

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
2.0.0b1. Von 2.0.0b1 aus hat ein Tester das Update direkt angeboten bekommen.
Der Umstieg von 1.0 ist am echten System nicht ausprobiert.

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
bisher als Tank mit Größe 11 abgeglichen hat, sieht nach dem Wechsel mit der
nächsten Messung kg.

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
- **Die kg sind ein Richtwert:** Bei einem Tester schwankte der Rohwert an einem
  Tag so stark, dass es gut 1 kg ausmacht. Die Werte wichen auch von denen der
  Apps ab, bei einer Flasche um rund 2 kg; welcher stimmt, ist noch offen. Wenn es
  auf den Gasvorrat ankommt, nicht allein auf die Anzeige verlassen.

## Tank abgleichen

Der Sensor liefert einen Rohwert, keine Liter. In den Einstellungen der
Integration gibt es drei Wege:

| Weg | Vorgehen |
|---|---|
| Tank abgleichen | Tank auf eine bekannte Menge bringen und sie angeben; es wird neu gemessen. |
| Datei aus der SuperSense-App laden | Die Einstellungen als `.cwsettings` [aus der App exportieren](#datei-cwsettings) und hier wählen. |
| Rohwerte eintragen | Rohwerte für 0, 20, 40, 60, 80 und 100 % von Hand. Punkte dazwischen (etwa 50 %) bleiben erhalten, außer man nimmt den Haken heraus. |

Zwischen den Punkten wird gerade gerechnet, außerhalb auf leer bzw. voll
begrenzt. Für alle Modelle gilt:

- **Leer und voll immer selbst abgleichen.** Der Rohwert bei leerem Tank ist nicht
  unbedingt 0 (am Laser Pro von brewie12 etwa 200), und auch die Vorgabe leer 0 /
  voll 2475 passt nicht zu jedem Sensor. Bis dahin sind Liter und Prozent nur
  grob.
- Die Menge steigt nur bei gleichmäßig geformten Tanks linear mit der Höhe. Bei
  anderen braucht es Stützpunkte zwischen leer und voll.

Beobachtungen eines Testers:

- Ein Solid meldet höchstens 2500. Ist der Tank dann noch nicht ganz voll, bleibt
  die Anzeige ab dort stehen.
- Je nach Einbau misst der Sensor die untersten Liter nicht. Dort hilft auch kein
  Abgleich.
- Abgemessen füllen und die Rohwerte in 20-%-Schritten eintragen ergab bei einem
  Tank mit knapp 100 L zwischen 20 und 80 L etwa 1 L Genauigkeit.

## Datei .cwsettings

- **SuperSense-App:** Einstellungen → Füllstände → Export (so vom Autor in seiner
  App gefunden).
- **DigiCamper-App:** Ein Tester hat die Datei von dort. Bei ihm bot die
  SuperSense-App keinen Export an; das kann also je nach App-Version oder
  Handysystem abweichen.

Die Datei wird bei Gasflaschen nur in kg übernommen, bei Tanks nur in Litern. Die
Einheit `kg` ist in einer Datei aus der DigiCamper-App belegt.

Enthält die Datei einer Gaswaage keine Rohwerte, wird nur die Füllmenge
übernommen. Der Abgleich muss trotzdem gemacht werden.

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
