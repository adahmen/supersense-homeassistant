# SuperSense für Home Assistant

> **Beta, vom Autor nicht am echten Sensor getestet.** Version 2.0.0b1 wurde nur
> mit einem vorgespielten Sensor geprüft. Rückmeldungen bitte in
> [Issue #1](https://github.com/adahmen/supersense-homeassistant/issues/1).

Zeigt den Füllstand eines SuperSense-Sensors in Home Assistant an. Die
Integration fragt den Sensor direkt über Bluetooth ab, ohne Hub, ESP32 oder
Cloud. Dieses Projekt ist unabhängig vom Hersteller; das Protokoll stammt aus
einer Analyse der SuperSense-App.

## Stand der Modelle

| Modell | Stand |
|---|---|
| SuperSense Laser Pro | Protokoll von Dritten an diesem Modell bestätigt ([brewie12/supersense-laser-pro-ha](https://github.com/brewie12/supersense-laser-pro-ha)); **diese Integration** ist daran nicht getestet |
| Schlauchsensor mit eigenem Bluetooth | nicht getestet |
| SuperSense Solid | nicht getestet, unklar, ob das Protokoll passt |
| SuperSense Laser | nicht getestet, unklar, ob das Protokoll passt |

Teststand:

- Automatische Tests: Home Assistant **2026.10.4** und **2024.12.0**.
- Zusätzlich in einem laufenden Home Assistant **2026.12.3** mit vorgespieltem
  Sensor ausprobiert: Umstieg von vier Einträgen aus 1.0, Messwerte, Einrichtung
  und alle Einstellungsdialoge.
- Weiterhin **nicht am echten Sensor getestet**. Der Update-Weg über HACS bzw.
  Marketplace ist **nicht ausprobiert**.

## Voraussetzungen

- Home Assistant ab 2024.12 mit eingerichteter Bluetooth-Integration
- SuperSense mit eigenem Bluetooth, mit 12 V versorgt und in Reichweite. Der
  Rohwert muss mit dem Füllstand steigen.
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

## Anleitung für Tester

### Update von 1.0

Die eingerichteten Sensoren bleiben erhalten, samt Namen und Verlauf. **Nicht**
löschen und neu anlegen. Vorher ein Backup machen. Die folgenden Schritte über
HACS bzw. Marketplace sind nicht ausprobiert.

**Ab 2026.11:**

1. Home Assistant neu starten.
2. **Einstellungen → Marketplace** öffnen und SuperSense anklicken. Dabei wird
   der Stand neu geladen.
3. Unter **Einstellungen → Updates** das Update für SuperSense installieren. Es
   trägt statt einer Versionsnummer eine kurze Buchstaben-Zahlen-Folge.
4. Home Assistant neu starten.

**Bis 2026.10:**

1. **HACS** öffnen und SuperSense anklicken.
2. Menü mit den drei Punkten → **Redownload** (Erneut herunterladen).
3. Home Assistant neu starten.

Kontrolle: Unter **Einstellungen → Geräte & Dienste → SuperSense** steht Version
2.0.0b1. Spätere Betas kommen nur mit dem Schalter **Pre-release** des
Repositorys (standardmäßig deaktivierte Entität von HACS bzw. Marketplace).

### Tank abgleichen

Der Sensor liefert einen Rohwert, keine Liter. In den Einstellungen der
Integration gibt es drei Wege:

| Weg | Vorgehen |
|---|---|
| Tank abgleichen | Tank auf eine bekannte Menge bringen und sie angeben; es wird neu gemessen. |
| Datei aus der SuperSense-App laden | In der App die Einstellungen als `.cwsettings` sichern und hier wählen. |
| Rohwerte eintragen | Rohwerte für 0, 20, 40, 60, 80 und 100 % von Hand. |

Zwischen den Punkten wird gerade gerechnet, außerhalb auf leer bzw. voll
begrenzt. Für alle Modelle gilt:

- **Leer und voll immer selbst abgleichen.** Der Rohwert bei leerem Tank ist nicht
  unbedingt 0 (am Laser Pro von brewie12 etwa 200), und auch die Vorgabe leer 0 /
  voll 2475 passt nicht zu jedem Sensor. Bis dahin sind Liter und Prozent nur
  grob.
- Die Menge steigt nur bei gleichmäßig geformten Tanks linear mit der Höhe. Bei
  anderen braucht es Stützpunkte zwischen leer und voll.

## Sensoren

| Sensor | Einheit | |
|---|---|---|
| Füllstand | L | |
| Füllstand Prozent | % | |
| Letzte Messung | Zeitpunkt | Diagnose |
| Rohwert | | Diagnose, zunächst deaktiviert |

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

Die Tankgröße bleibt erhalten. Der Temperatursensor entfällt, weil nicht belegt
ist, dass der Sensor eine Temperatur liefert. „Füllstand Rohwert“ hieß fälschlich
Milliliter und hat jetzt keine Einheit. Bitte den Tank abgleichen.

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
