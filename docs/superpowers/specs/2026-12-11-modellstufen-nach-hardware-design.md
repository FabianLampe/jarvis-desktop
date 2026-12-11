# Modellstufen nach Hardware — Design

Stand: 2026-12-11 · Ansatz A (gemeinsame Leistungsstufen für Mac und Windows), von Fabian gewählt.

## Warum

Jarvis soll für andere herunterladbar sein. Wer es einrichtet, bekommt automatisch Sprachmodelle,
die zu **seinem** Gerät passen. Heute passt sich nur der Mac an (nach Arbeitsspeicher); jeder
Windows-PC bekommt fest das auf Fabians GTX 1660 Ti abgestimmte Profil `home`. README und
`config.yaml` beschreiben außerdem Fabians Geräte und Vorlieben (48 GB/M5 Pro, 1660 Ti, Hamburg,
eigenes GitHub-Repo).

## Ziele

- Mac (Apple Silicon und Intel) und Windows (mit/ohne Nvidia-Karte): Die Einrichtung erkennt die
  Hardware, empfiehlt eine Stufe und lädt deren Modelle.
- Man kann bei der Einrichtung eine andere Stufe wählen (z. B. kleiner, um Platz zu sparen).
- README, Einrichtungsanleitung und `config.yaml` sind gerätneutral; Persönliches steht nur in
  der nicht eingecheckten `config.local.yaml`.
- Das Wetter gilt für den Ort, an dem das Gerät gerade ist (Ortungsdienste), nicht für einen festen Ort.

## Nicht-Ziele

- Linux (später, eigenes Projekt).
- Modelle online suchen oder automatisch ungetestete Modelle wählen.
- AMD-/Intel-Grafikkarten unter Windows gezielt nutzen (sie zählen wie „keine Nvidia-Karte“).

## Anti-Ziele

- Fabians Geräte dürfen sich nicht verschlechtern: Sein Mac bekommt weiter dieselben Modelle,
  sein Windows-PC kann weiter `home` nutzen.
- Nie ein Modell laden, das das Gerät überfordert (lieber eine Stufe zu klein).
- Nie ohne Rückfrage herunterladen (wie bisher; `--yes` zählt als Zustimmung).

## Ansätze

| | Ansatz | Abwägung |
|---|---|---|
| **A (gewählt)** | Gemeinsame Stufen, Hardware-Erkennung ergibt „Speicher fürs Modell“ | eine Logik, vorhersehbar, testbar; Modelle je Stufe werden von Hand gepflegt |
| B | Getrennte Profile je System (`win-cpu`, `win-6gb` …) | feiner abstimmbar, aber doppelte Pflege |
| C | Beim Einrichten online das größte passende Modell suchen | aktuell, aber ohne verlässliche Schnittstelle und mit ungetesteten Modellen |

## Entwurf

### Stufen (plattformneutral)

| Stufe | Modelle | Download | Gedacht für |
|---|---|---|---|
| `lite` | `qwen2.5:3b` | ~1,9 GB | 8 GB Arbeitsspeicher, ältere/schwache Geräte |
| `small` | `qwen2.5:7b` | ~4,7 GB | Mac 12–23 GB · Nvidia 6–11 GB · ohne Grafikkarte ab 16 GB RAM |
| `mid` | `qwen2.5:14b` | ~9 GB | Mac 24–39 GB · Nvidia 12–23 GB |
| `large` | bisheriges Profil `mac` (gemma4:26b, qwen2.5:7b, qwen4:35b-a3b) | ~56 GB | Mac ≥ 40 GB · Nvidia ≥ 24 GB **und** ≥ 48 GB RAM |

Die alten Namen bleiben als Aliasse gültig, damit bestehende `config.local.yaml` weiterlaufen:
`mac` → `large`, `mac-mid` → `mid`, `mac-small` → `small`. `home` (Fabians Windows-PC: 3B + 7B-Schwerlast,
Platz für XTTS auf der GPU) und `dev` bleiben als eigene, wählbare Profile.

### Erkennung → Empfehlung

- **Apple Silicon:** Arbeitsspeicher (Unified Memory), Schwellen wie heute (40/24/12, 2 GB Toleranz).
- **Windows mit Nvidia:** Grafikspeicher aus `nvidia-smi` entscheidet; `large` zusätzlich nur mit ≥ 48 GB RAM.
- **Ohne nutzbare Grafikkarte** (Windows ohne Nvidia, Intel-Mac): Modell läuft auf dem Prozessor →
  höchstens `small` (ab 16 GB RAM), sonst `lite`. Begründung: größere Modelle sind dort zu langsam.

`profile: auto` nutzt dieselbe Empfehlung (in `jarvis_core/config.py`), damit App, Prüfung und
Einrichtung dasselbe sehen.

### Einrichtung (`python -m jarvis_core.setup_models`)

Zeigt die erkannte Hardware, die Stufen mit Downloadgröße und markiert die Empfehlung, z. B.:

```
Erkannt: Windows · NVIDIA RTX 3060 (12 GB) · 32 GB RAM
  1  lite   qwen2.5:3b     ~1,9 GB
  2  small  qwen2.5:7b     ~4,7 GB
▸ 3  mid    qwen2.5:14b    ~9 GB    (empfohlen)
  4  large  …              ~56 GB   (zu groß für dieses Gerät)
Stufe wählen [Enter = 3]:
```

- Enter übernimmt die Empfehlung; eine andere Nummer wählt diese Stufe. Eine größere Stufe als
  empfohlen ist möglich, wird aber als „zu groß“ gekennzeichnet und noch einmal bestätigt.
- Weicht die Wahl von der Empfehlung ab, schreibt die Einrichtung `profile: <stufe>` in
  `config.local.yaml` (bestehende Zeile ersetzen, Kommentare bleiben). Sonst bleibt `auto`.
- Ist in `config.local.yaml` schon ein festes Profil gesetzt, wird dieses gezeigt und nicht gefragt
  (`--choose` fragt trotzdem). `--yes` nimmt ohne Frage die Empfehlung bzw. das gesetzte Profil.
- Danach wie bisher: fehlende Modelle anzeigen, einmal fragen, laden.

### Prüfung (`--check` / doctor)

Zeigt erkannte Hardware, empfohlene und aktive Stufe.

### Neutralisieren

- README und `docs/EINRICHTUNG.md`: Anforderungen und Stufentabelle allgemein; keine Gerätedaten
  von Fabian. Hinweis für Windows mit geklonter Stimme auf der GPU: Profil `home`.
- `config.yaml`: Kommentare ohne Fabians Geräte. `briefing.github_repo` hat keinen Standard mehr
  (leer ⇒ Briefing lässt Issues weg und nennt, wo man es einträgt); Fabians Repo kommt in seine
  `config.local.yaml` und als Beispiel in `config.local.example.yaml`.

### Standort fürs Wetter: Ortungsdienste des Systems (Fabians Wahl)

Kein fester Ort mehr (bisher Hamburg). Briefing-Wetter und „Wie wird das Wetter?“ nutzen den
**aktuellen Standort** aus den Ortungsdiensten des Systems (GPS/WLAN, auf ~100 m genau).

Reihenfolge: fester Ort in `config.local.yaml` (`briefing.weather: {lat, lon, ort}`) → erkannter
Standort → keiner (Briefing sagt, dass der Ort unbekannt ist und wie man Ortung freigibt oder einen
Ort einträgt). `briefing.weather: {auto: false}` schaltet die Ortung ab. **Kein** Ausweichen auf
IP-Ortung. Ergebnis wird im Datenordner zwischengespeichert (höchstens alle 30 min neu).

**macOS — Test vom 2026-12-11 auf Fabians Mac:**

| Versuch | Ergebnis |
|---|---|
| CoreLocation direkt aus der `.venv`-Python | sofort abgelehnt, keine Freigabe-Frage |
| AppleScript-App (`osacompile`) mit `do shell script` | ebenso abgelehnt, keine Frage |
| **kleines App-Paket mit kompiliertem Starter** (eigene Bundle-ID, Ortungstext in Info.plist, ad-hoc signiert), Start über `open -W` | **Frage erscheint, danach Standort ±40 m und Ortsname per CLGeocoder** |

Daraus: Die Einrichtung baut im Datenordner ein Hilfs-App-Paket „Jarvis Standort.app“
(Bundle-ID z. B. `local.jarvis.standort`, `LSUIElement`, Ortungstexte), ad-hoc signiert mit dem
eingebauten `codesign`. Der Starter ist ein winziges C-Programm, das die `.venv`-Python mit dem
Standort-Skript ausführt; Pfade liest er aus dem Paket (nicht fest einkompiliert). Weil nicht jeder Mac
einen Compiler hat, liegt der Starter **vorkompiliert (universal: arm64 + x86_64) samt Quelltext** im
Repo; mit vorhandenem `clang` baut die Einrichtung ihn neu. Quarantäne-Attribut wird entfernt.
Jarvis startet die Hilfs-App unsichtbar (`open -W -g`), sie schreibt das Ergebnis als JSON, Jarvis liest es.
Die Einrichtung startet sie einmal, damit die Freigabe-Frage gleich dort kommt.
Neues Paket: `pyobjc-framework-CoreLocation` (nur macOS).

**Windows:** `Windows.Devices.Geolocation` über das Paket `winrt-Windows.Devices.Geolocation`
(Voraussetzung: Ortung an und „Desktop-Apps den Zugriff erlauben“). Ortsname: ohne weiteren
Online-Dienst nicht verfügbar ⇒ Anzeige „aktueller Standort“, außer ein Ort ist eingetragen.
Auf echtem Windows ungetestet ⇒ OFFENE-PUNKTE.

## Dem Umsetzenden überlassen

- Genaue Hilfsfunktionen und Datenstruktur der Hardware-Erkennung (testbar ohne echte Hardware:
  `nvidia-smi`, RAM und Plattform werden in Tests vorgegeben).
- `gpu_monitor`: für die neuen Stufen automatisch an, wenn `nvidia-smi` vorhanden ist.
- Windows-Skripte: `setup_windows.ps1` ruft `setup_models` schon auf; nur prüfen, dass die Auswahl
  im Konsolenfenster funktioniert. Auf echtem Windows ungetestet → in OFFENE-PUNKTE eintragen.
