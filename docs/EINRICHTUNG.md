# Jarvis auf einem neuen Gerät einrichten

Diese Anleitung bringt Jarvis auf einen anderen Mac oder Windows-PC. Die Einrichtung läuft mit
**einem Befehl** und fragt nach, bevor sie etwas installiert oder Modelle herunterlädt.

| | macOS | Windows |
|---|---|---|
| System | macOS 13 oder neuer, Apple Silicon empfohlen (Intel geht, aber langsamer und ohne Qwen-Klonstimme) | Windows 10/11 mit WebView2 (ist bei Windows 11 dabei) |
| Arbeitsspeicher | ab 8 GB; das Modellprofil passt sich an (siehe unten) | ab 8 GB |
| Speicherplatz | 5–60 GB, je nach Profil | ca. 10 GB |
| Internet | für die Einrichtung (Pakete, Modelle) | für die Einrichtung |

Linux wird nicht unterstützt: Es gibt nur Plattformanpassungen für macOS und Windows.

## 1. Projekt auf das Gerät holen

Mit Git (empfohlen, Updates später mit `git pull`):

```sh
git clone https://github.com/FabianLampe/jarvis-desktop.git
cd jarvis-desktop
git checkout macos-jarvis        # Zweig mit dem aktuellen Stand
```

Ohne Git: den Projektordner kopieren (USB-Stick, Cloud). **Diese Ordner nicht mitkopieren**, sie gehören
zum alten Gerät und werden neu angelegt: `.venv`, `.venv-qwen`, `.venv-mflux`, `.chrome-jarvis*`,
`.pytest_cache`, `__pycache__`.

## 2. Einrichtung starten

**macOS:** Terminal im Projektordner öffnen und ausführen:

```sh
./start_jarvis_mac.sh --setup
```

**Windows:** Im Projektordner `setup_windows.bat` doppelklicken.

Das Skript erledigt der Reihe nach:

1. **Python** finden (macOS 3.11–3.13, Windows 3.11). Fehlt es, bietet es die Installation an
   (macOS über Homebrew, Windows über winget). Sonst nennt es den Download-Link.
2. **Programmumgebung** `.venv` im Projektordner anlegen und alle Pakete hineinladen. Am System wird
   nichts verändert.
3. **Eigene Einstellungen:** legt `.env` (Zugangsdaten) und `config.local.yaml` (Einstellungen dieses
   Geräts) an.
4. **Ollama** (führt die Sprachmodelle lokal aus) installieren bzw. starten und die **Modelle** des passenden
   Profils laden. Vorher zeigt es die Downloadgröße an und fragt nach.
5. **Standort:** stößt die Ortungsfreigabe für das Wetter an (siehe „Standort für das Wetter“).
6. **Prüfung** (`--check`): zeigt, was fertig ist und was noch fehlt.

Dauer: 5–15 Minuten plus Modell-Download.

## 3. Starten

| | macOS | Windows |
|---|---|---|
| App mit Sprache | `./start_jarvis_mac.sh` | `start_jarvis.bat`, dazu `start_daemon.bat` für die Sprache |
| Prüfung | `./start_jarvis_mac.sh --check` | `.venv\Scripts\python.exe -m jarvis_core.doctor` |
| Fehlende Modelle laden | `./start_jarvis_mac.sh --models` | `.venv\Scripts\python.exe -m jarvis_core.setup_models` |
| Mikrofon testen | `./start_jarvis_mac.sh --mic` | `.venv\Scripts\python.exe -m voice_daemon.selfcheck` |

Beim ersten Start fragt macOS nach dem **Mikrofon**: für das Terminal erlauben. Alle weiteren Freigaben
(Bildschirm, Bedienungshilfen, Kamera …) erst, wenn die jeweilige Funktion gebraucht wird; die Übersicht
steht im README unter „macOS permissions“.

## Welches Modellprofil?

`profile: auto` wählt eine Stufe nach der erkannten Hardware: auf dem Mac nach dem Arbeitsspeicher, unter
Windows nach dem Grafikspeicher der Nvidia-Karte (und dem Arbeitsspeicher). Ohne nutzbare Grafikkarte gilt
höchstens `small`. Du musst nichts einstellen.

| Stufe | Modelle | Download | Gedacht für |
|---|---|---|---|
| `lite` | qwen2.5:3b | ca. 1,9 GB | 8 GB Arbeitsspeicher, ältere/schwache Geräte |
| `small` | qwen2.5:7b | ca. 4,7 GB | Mac 12–23 GB · Nvidia 6–11 GB · ohne Grafikkarte ab 16 GB RAM |
| `mid` | qwen2.5:14b | ca. 9 GB | Mac 24–39 GB · Nvidia 12–23 GB |
| `large` | gemma4:26b, qwen2.5:7b (Schnellspur), qwen4:35b-a3b (Denken/Schwerlast) | ca. 56 GB | Mac ab 40 GB · Nvidia ab 24 GB **und** ab 48 GB RAM |
| `home` | qwen2.5:3b, qwen2.5:7b (Schwerlast) | ca. 6,6 GB | Windows, 6-GB-Nvidia, Klonstimme auf der GPU (selbst wählen) |

Die alten Namen `mac`, `mac-mid` und `mac-small` gelten weiter als Aliasse für `large`, `mid` und `small`.

**Windows-PC mit Klonstimme (XTTS) auf einer 6–8-GB-Nvidia-Karte:** `profile: home` in `config.local.yaml`
eintragen. `auto` würde `small` wählen (qwen2.5:7b mit 8k Kontext); zusammen mit XTTS auf der Grafikkarte
reicht der Grafikspeicher dann nicht. Die Umgebungsprüfung (`python -m jarvis_core.doctor`) weist darauf hin.

Die Einrichtung zeigt die erkannte Hardware samt empfohlener Stufe und fragt vor jedem Download. Eine andere
Stufe wählst du mit `./start_jarvis_mac.sh --models --choose` (Windows:
`.venv\Scripts\python.exe -m jarvis_core.setup_models --choose`); die Wahl landet als `profile:` in
`config.local.yaml`. Von Hand geht es auch: dort z. B. `profile: small` eintragen und danach
`./start_jarvis_mac.sh --models` ausführen. Kleinere Modelle antworten schneller, verstehen aber
mehrstufige Aufgaben schlechter.

## Standort für das Wetter

Das Wetter nutzt den Standort des Geräts. Die Einrichtung stößt die Freigabe einmal an; diesen Schritt
allein wiederholen: `.venv/bin/python -m jarvis_core.location --setup` (macOS) bzw.
`.venv\Scripts\python.exe -m jarvis_core.location --setup` (Windows).

- **macOS:** Eine kleine Hilfs-App „Jarvis Standort“ fragt nach der Ortung. Im Dialog „Erlauben“ wählen; später
  änderbar unter Systemeinstellungen → Datenschutz & Sicherheit → Ortungsdienste → „Jarvis Standort“.
- **Windows:** Einstellungen → Datenschutz → Position → „Desktop-Apps den Zugriff auf Ihre Position erlauben“.

Es gibt keine Ortung über die IP-Adresse. Ohne Freigabe sagt Jarvis, dass er den Standort nicht kennt. Im Log
steht nur der Ortsname, nie die Koordinaten. Ein ermittelter Standort gilt 30 Minuten; scheitert eine neue
Ortung oder dauert sie zu lange (etwa beim ersten Briefing am Morgen), nimmt Jarvis den zuletzt bekannten
Standort, wenn er jünger als 24 Stunden ist. Ein fester Ort hat Vorrang und kommt in `config.local.yaml`
(`briefing: {weather: {lat: 52.52, lon: 13.40, ort: "Berlin"}}`); mit `briefing: {weather: {auto: false}}`
ist die Ortung ganz aus.

## Eigene Einstellungen: `config.local.yaml`

`config.yaml` gilt für alle Geräte und wird eingecheckt. Was nur für **ein** Gerät gilt, steht in
`config.local.yaml` daneben. Diese Datei wird nie eingecheckt und überschreibt Werte aus `config.yaml`.
Zuordnungen werden zusammengeführt, Listen ersetzt.
Die Vorlage `config.local.example.yaml` zeigt typische Einträge:

```yaml
profile: small
experience:
  music_file: "~/Music/Back In Black.mp3"
briefing:
  weather: { lat: 52.52, lon: 13.40, ort: "Berlin" }
voice:
  tts_engine: "qwen"
integrations:
  google_calendar: { enabled: true }
```

Ohne Einträge läuft Jarvis mit Standardwerten: Edge-Stimme, Wetter am erkannten Standort, keine Musik, keine
Integrationen.

## Was nicht über Git mitkommt

Diese Dateien sind persönlich oder geheim und werden deshalb nicht eingecheckt. Bei Bedarf von Hand auf
das neue Gerät kopieren (gleicher Pfad im Projektordner):

| Datei / Ordner | Wofür | Ohne sie |
|---|---|---|
| `config.local.yaml` | eigene Einstellungen | Standardwerte |
| `.env` | Tokens (GitHub, Home Assistant, Telegram …) | Integrationen aus |
| `.secrets/` | Google-Anmeldung (Gmail, Kalender) | kein Gmail/Kalender im Briefing; neu anmelden: siehe README |
| `voice_daemon/assets/jarvis_reference.wav` (+ `.txt`) | Klonstimme | Edge-Stimme bzw. macOS-Stimme |
| Musikdatei | Aufwach-Musik | Animation und Briefing ohne Musik |
| `~/Library/Application Support/Jarvis` (Windows: `%APPDATA%\Jarvis`) | Gedächtnis, Erinnerungen, Dokumentwissen | Jarvis startet ohne Erinnerungen |

Den Datenordner nur kopieren, solange Jarvis auf **beiden** Geräten beendet ist.

## Optionale Extras

| Extra | Einrichtung |
|---|---|
| Klonstimme (Mac, Apple Silicon) | `./start_jarvis_mac.sh --qwen`, dann `./start_jarvis_mac.sh --voice-ref "Jarvis voice.mp3"`, in `config.local.yaml`: `voice: {tts_engine: "qwen"}` |
| Browser-Steuerung | Node.js und Google Chrome installieren (`brew install node` bzw. `winget install OpenJS.NodeJS.LTS`) |
| Daten-/Dokumentwerkzeuge | `.venv/bin/python -m pip install -r requirements-tools.txt` |
| Gmail/Kalender, GitHub, Spotify … | README, Abschnitte „Daily briefing“ und „Integrations“ |

## Probleme

| Meldung | Lösung |
|---|---|
| `Python 3.11–3.13 nicht gefunden` | Python von python.org installieren, Einrichtung erneut starten |
| `Ollama … nicht erreichbar` | Ollama-App starten (Menüleiste bzw. Taskleiste), dann `--check` |
| `✗ modellname → ollama pull …` | `./start_jarvis_mac.sh --models` (Windows: `… -m jarvis_core.setup_models`) |
| Modell lädt nicht / „requires a newer version“ | Ollama aktualisieren (qwen4 braucht Ollama ≥ 0.40.21) |
| Jarvis hört nichts | Mikrofonfreigabe fürs Terminal prüfen, `./start_jarvis_mac.sh --mic` |
| Antworten sehr langsam | kleineres Profil in `config.local.yaml` wählen |

Die Einrichtung kann jederzeit erneut laufen. Sie überspringt, was schon da ist, und überschreibt keine
eigenen Einstellungen.
