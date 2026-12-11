# Offene Punkte – was Jarvis noch können soll

Diese Liste wird bei jeder Arbeitssitzung am Projekt aktualisiert: Neues kommt dazu, Erledigtes wandert
mit Datum nach unten unter „Erledigt“. Prioritäten: **Hoch** = stört im Alltag oder blockiert etwas,
**Mittel** = deutlicher Gewinn, **Niedrig** = nett zu haben.

Stand: 2026-12-11

## Entscheidungen, die Fabian treffen muss

- [ ] **Bildgenerierung einschalten?** Programm-Umgebung `.venv-mflux` (1,3 GB) liegt bereit. Es fehlt das
      Modell: ca. 34 GB (FLUX schnell, beste Qualität) oder ca. 6 GB (Z-Image-Turbo 4-bit). Neben gemma4 wird
      der Arbeitsspeicher knapp. Danach `image_generation.enabled: true` in `config.yaml`.
- [ ] **qwen4:35b-a3b auch als Hauptmodell statt gemma4:26b?** Benchmark 2026-12-04 (je ein Lauf, gemischt):
      Jarvis-Aufgaben 90 % vs. 81 %, Code ohne Thinking 82 % vs. 94 %, etwas langsamer (64 vs. 79 Tokens/s).
      Vorteil: ein Modell für alles (Thinking an/aus), kein Einwechseln mehr. Vor der Entscheidung einen
      zweiten Messlauf machen (gemma4 schwankte zwischen 81 % und 95 %).
- [ ] **Kurzbefehle ohne Rückfrage:** Welche Kurzbefehle dürfen direkt laufen? → `shortcuts.allowed` in
      `config.yaml` (z. B. ein Kurzbefehl „Nicht stören an“).
- [ ] **Lizenz fürs Repository?** Es gibt keine `LICENSE`-Datei; ohne sie darf niemand den Code
      offiziell nutzen oder verändern. Wenn Jarvis öffentlich zum Herunterladen gedacht ist: Lizenz wählen
      (z. B. MIT oder GPL) und in der README nennen.
- [ ] **`CONTEXT.md` enthält noch Fabians Hardware** (GTX 1660 Ti, Laufwerke …) und wird von der README
      verlinkt. Neutralisieren oder die Hardware-Tabelle in ein privates Dokument verschieben?

## Einrichtung auf dem Mac (einmalig)

- [ ] Kamerafreigabe für Terminal (Systemeinstellungen → Datenschutz & Sicherheit → Kamera)
- [ ] Bedienungshilfen für Terminal (… → Bedienungshilfen) – für „Tippe in …“ und Mac-Apps bedienen
- [ ] Automation für Musik, Notizen, System Events (macOS fragt beim ersten Mal)
- [ ] Ortungsdienste für Terminal – sonst bleibt der WLAN-Name in der Netzwerkübersicht verborgen
- [ ] Kurzbefehl für „Nicht stören“ anlegen (macOS bietet dafür keinen direkten Befehl)

## Einrichtung auf Fabians Windows-PC

- [ ] **Dort `profile: home` in `config.local.yaml` setzen.** Seit den Modellstufen wählt `auto` auf der
      GTX 1660 Ti (6 GB) die Stufe `small` (qwen2.5:7b, 8k Kontext); zusammen mit der Klonstimme (XTTS) auf
      der Grafikkarte reicht der Grafikspeicher nicht.

## Noch nicht live getestet

- [ ] **Windows-Einrichtung** (`setup_windows.bat` → `scripts/setup_windows.ps1`) auf einem echten Windows-PC:
      winget-Installation von Python 3.11 und Ollama, Modell-Download, Start danach
- [ ] Einrichtung auf einem **kleineren Mac** (Stufe `small`/`mid`): Antwortqualität und Tempo der
      kleineren Modelle im Alltag, ggf. bessere Modellwahl je Speichergröße; Stufenwahl (`--models --choose`)
- [ ] **Stufenerkennung und Standort auf echtem Windows** (mit und ohne Nvidia-Karte): `nvidia-smi`-Auswertung,
      empfohlene Stufe, Ortung über WinRT (die API-Namen sind ungeprüft) samt Freigabetext
- [ ] **Erstes Startbriefing nach einer Nacht** (Standort-Zwischenspeicher abgelaufen): schafft die Ortung
      es dank Vorab-Ortung beim App-Start in die Briefing-Zeit, oder kommt der 24-h-Ersatz bzw. „Wetter gerade
      nicht erreichbar“?
- [ ] **Ortungsfreigabe mit anderem Python** als Homebrew (python.org-Installer, pyenv, uv): startet die
      Hilfs-App „Jarvis Standort“ den Interpreter, und erscheint der Freigabedialog?
- [ ] **Mac ohne Command Line Tools:** Hilfs-App nutzt den mitgelieferten Starter, kein Dialog
      „Entwicklerwerkzeuge installieren“
- [ ] **Windows mit `profile: home` + XTTS:** Grafikspeicher reicht, Hinweis der Umgebungsprüfung verschwindet
- [ ] Kamerafoto und Gesichtsanalyse (`camera_look`) – wartet auf Kamerafreigabe
- [ ] Kamera beobachten (`camera_watch_start`) mit echter Bewegung und Sprachmeldung
- [ ] Kurzbefehl tatsächlich ausführen (`shortcut_run`)
- [ ] Apple Music abspielen, Suche in der echten Mediathek (`music_control`)
- [ ] Notiz anlegen (`notes_create`)
- [ ] In eine App tippen (`app_type_text`) inkl. Abbruch, wenn die App nicht nach vorne kommt
- [ ] Wächter in der laufenden App: Meldung bei Termin/Platte/Akku und per Stimme
- [ ] Bild in den Chat einfügen/hineinziehen in der echten Oberfläche
- [ ] Windows: Panel-Fenster lässt die Taskleiste noch nicht frei (`work_area` nur für macOS umgesetzt,
      unter Windows zählt der ganze Bildschirm)

## Fähigkeiten – offen

### Hoch
- [ ] **Mail** (Gmail): Mails suchen, zusammenfassen, Entwürfe schreiben; Senden nur mit Bestätigung.
      Bisher nur Lesen fürs Tagesbriefing. *Bewusst zurückgestellt (2026-11-10).*
- [ ] **Webseiten mit JavaScript lesen:** Recherche liest solche Seiten nicht, seit der Browser-Ausweg aus
      Sicherheitsgründen entfernt wurde. Sichere Variante: Browser mit derselben Prüfung auf öffentliche
      Adressen (Anfragen an LAN/localhost abfangen, Ziel-URL nach dem Laden prüfen).
- [ ] **Mehrstufige Aufgaben schneller:** 30–50 s, weil bei mehreren Arbeitsschritten automatisch das
      Denk-Modell (qwen3.8) eingewechselt wird. Regel in `jarvis_core/router.py` (`wants_reasoning`) feiner fassen.

### Mittel
- [ ] **Nachrichten senden** (iMessage/WhatsApp) – geht derzeit nur über einen eigenen Kurzbefehl.
- [ ] **Smart Home direkt:** Home Assistant ist eingebaut, aber nicht eingerichtet (`JARVIS_HA_URL`,
      `JARVIS_HA_TOKEN`); HomeKit nur über Kurzbefehle.
- [ ] **Spotify** einrichten (`JARVIS_SPOTIFY_CLIENT_ID` + Login) – Apple Music funktioniert ohne Konto.
- [ ] **Apple Erinnerungen/Kalender-App** statt nur eigener Erinnerungen und Google Kalender.
- [ ] **Kurzbefehl-Ausgabe:** Manche Kurzbefehle liefern ihr Ergebnis nicht auf stdout; dann meldet Jarvis
      nur „ausgeführt“.
- [ ] **„Was läuft gerade?“ ist doppeldeutig** (Musik oder laufende Aufgaben) – Rückfrage oder Kontext nutzen.
- [ ] **Telegram/Discord** sind eingebaut, aber aus.

### Niedrig
- [ ] Gesten über die Kamera (bewusst weggelassen; datenschutzseitig heikel).
- [ ] Offline-Übersetzung (argostranslate) einrichten.
- [ ] Netzwerk-Wächter meldet in großen, geteilten Netzen (> 64 Geräte) bewusst nichts – zu Hause prüfen.

## Bewusst nicht

- Gesichtserkennung/Identifizierung von Personen (biometrische Daten).
- Automatische Modell-Downloads ohne Rückfrage.
- Linux-Unterstützung – später, eigenes Projekt (Plattform `other` bleibt ohne neue Funktionen).

## Erledigt

### 2026-12-11

- README überarbeitet: einheitlich Englisch, Inhaltsverzeichnis, Kurzstart, Übersichtstabellen
  (Stufen, Konfigurationsdateien, Bedienung, Sprachbefehle), Abschnitt Datenschutz; lange Referenzteile
  (Startsequenz/Musik, Klonstimme, Reasoning-Details) aufklappbar.
- Modellstufen nach Hardware: `profile: auto` wählt `lite`/`small`/`mid`/`large` aus Apple-Silicon-Speicher
  bzw. Nvidia-Grafikspeicher (CPU höchstens `small`); alte Namen `mac`/`mac-mid`/`mac-small` bleiben Aliasse.
  Die Einrichtung zeigt Hardware und Empfehlung und lässt per `--models --choose` eine andere Stufe wählen;
  die Umgebungsprüfung nennt Hardware, Empfehlung, Profil und Standort.
- Wetter nach Gerätestandort: macOS-Hilfs-App „Jarvis Standort“ (Ortungsdienste), unter Windows WinRT;
  fester Ort in `config.local.yaml` hat Vorrang, `weather: {auto: false}` schaltet ab, keine IP-Ortung.
  Die Einrichtung stößt die Freigabe an (`python -m jarvis_core.location --setup`).
- Nachbesserungen Standort/Wetter: Vorab-Ortung beim App-Start; dauert die Ortung im Briefing zu lange,
  Ersatz aus dem Zwischenspeicher (bis 24 h) bzw. „Wetter gerade nicht erreichbar“ statt Freigabe-Hinweis;
  Hinweis passend zu macOS/Windows/Ortung aus; „An Ihrem Standort ist es …“ / „Aktueller Standort, heute: …“;
  Füllsätze orten nie selbst; keine Koordinaten mehr im Log (Wetterfehler, urllib3 bei `--debug`);
  Windows-Ortungsfehler als Warnung im Log; ohne Command Line Tools kein clang-Dialog; klare
  Fehlermeldung bei `lat: 52,52`, `auto: "false"` gilt als aus; Umgebungsprüfung warnt bei XTTS auf kleiner
  Nvidia-Karte. Tests berühren nie mehr den echten Datenordner oder die echte Ortung.
- Persönliche Angaben (eigenes Repository, Hamburg, Gerätedaten des Entwicklers) aus README und
  `config.yaml` entfernt; `briefing.github_repo` steht jetzt in der lokalen Konfiguration.
- Jarvis lässt sich auf anderen Geräten einrichten: ein Befehl je System (`./start_jarvis_mac.sh --setup`,
  `setup_windows.bat`) installiert nach Rückfrage Python, Ollama und die Modelle des passenden Profils.
- `profile: auto` wählt auf dem Mac nach Arbeitsspeicher (`mac`, `mac-mid`, `mac-small`, `lite`).
- Persönliche Einstellungen (Musikdatei, Startlinks, Klonstimme, Google Kalender) aus `config.yaml` in die
  nicht eingecheckte `config.local.yaml` verschoben; Vorlage `config.local.example.yaml`.
- Anleitung `docs/EINRICHTUNG.md` und README (Voraussetzungen, Profile, Einrichtung) aktualisiert.
- Chat-Fenster wurde unten/rechts abgeschnitten, wenn der Orb tief oder am Rand lag: Das Fenster bleibt
  jetzt im nutzbaren Bildschirmbereich (ohne Menüleiste/Dock), wird auf kleinen Bildschirmen gekürzt, und
  der Orb kehrt beim Zuklappen an seinen Platz zurück.

### 2026-12-04

- Ollama auf 0.40.21 aktualisiert, qwen4:35b-a3b geladen und gegen gemma4:26b / qwen3.8:27b gebenchmarkt
  (`scripts/model_bench.py`, `scripts/code_bench.py`).
- Reasoning/Schwerlast im Mac-Profil auf qwen4:35b-a3b umgestellt (vorher qwen3.8:27b): Code 94 % vs. 72 %,
  2–3× schneller; Jarvis sendet Denkstufe „medium“. Hauptmodell bleibt vorerst gemma4 (siehe oben).

### 2026-11-20
- Kamerafoto mit Bild-/Gesichtsauswertung, Bilder in den Chat einfügen, Skripte schreiben + in VS Code öffnen
- Apple Kurzbefehle, in Mac-Apps tippen, Programmier-Projekte (venv, Pakete, Commit, Push)
- Apple Music, Bildgenerierung (vorbereitet, aus), Kamera beobachten (Bewegung)
- Wetter-Rat, Vorlieben selbst merken, Spotlight-Suche, Systemaktionen, Apple Notizen, Einheiten, Timer
- Sicherheit: Daten können nicht mehr per DNS (dig/ping/nslookup mit präpariertem Hostnamen) hinausgeschmuggelt
  werden – nach fremden/persönlichen Inhalten fragt Jarvis bei Hostnamen nach; reine IP-Diagnose bleibt frei

### 2026-11-10
- Werkzeugauswahl durch das Modell, Schrittlimit 12
- Netzwerk (Überblick, Geräte, Speedtest, Ports), Rechner-Diagnose, Bildschirm ansehen
- Recherche mit Quellenbewertung, Schutz vor Prompt Injection, Wächter (Gerät/Termin/Platte/Akku)
- Kurze Antworten als Standard
