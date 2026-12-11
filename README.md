<div align="center">

# Jarvis Desktop

**A private, local AI assistant for macOS and Windows, with voice, tools and a daily briefing.**

![Platforms](https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey)
![Python](https://img.shields.io/badge/python-3.11%E2%80%933.13-blue)
![LLM](https://img.shields.io/badge/LLM-Ollama%20%28local%29-black)
![Language](https://img.shields.io/badge/UI-Deutsch-red)

</div>

An animated orb sits on your desktop. Click it to open a chat panel; say "Hey Jarvis" to talk to it.
Requests are handled by local language models through [Ollama](https://ollama.com). Conversations,
documents and memory stay on your machine. Jarvis answers in German and addresses you as "Sir".

---

## Contents

- [Highlights](#highlights)
- [Quick start](#quick-start)
- [Requirements](#requirements)
- [Model tiers](#model-tiers)
- [Configuration](#configuration)
- [Usage](#usage)
- [Features in detail](#features-in-detail)
  - [Daily briefing](#daily-briefing) · [Weather location](#weather-location) · [Voice](#voice) ·
    [Tools and safety](#tools-and-safety) · [Memory, documents, reminders](#memory-documents-reminders) ·
    [Automatic reasoning](#automatic-reasoning) · [Integrations](#integrations)
- [macOS permissions](#macos-permissions)
- [Privacy](#privacy)
- [Project layout](#project-layout)
- [Development](#development)
- [Documentation](#documentation)

---

## Highlights

| | |
|---|---|
| **Local first** | All language models run on your machine via Ollama. No account and no cloud model needed. |
| **Sized for your hardware** | Setup detects RAM and GPU and recommends a model tier, from 3B models on small laptops up to 35B models on large machines. |
| **Voice** | Wake word, German speech recognition, spoken answers, barge-in and follow-up questions. |
| **Tools with guard rails** | Terminal commands, files, apps, browser control, Git/GitHub, spreadsheets, charts, PDF/Word/Excel output and MCP servers. Risky actions need an explicit confirmation. |
| **Daily briefing** | Weather at your current location, unread Gmail, open GitHub issues and system status, read aloud on wake-up. |
| **Memory and documents** | Remembers facts, indexes your documents and answers with file-and-page citations. |
| **Automatic reasoning** | Complex requests are routed to a reasoning model; its thinking is never read aloud. |

## Quick start

```sh
git clone https://github.com/FabianLampe/jarvis-desktop.git
cd jarvis-desktop
git checkout macos-jarvis
```

| macOS | Windows |
|---|---|
| `./start_jarvis_mac.sh --setup` | double-click `setup_windows.bat` |
| `./start_jarvis_mac.sh` to start | `start_jarvis.bat` to start |

The setup is interactive and safe to run again. It:

1. finds Python (or offers to install it) and creates a private `.venv`;
2. installs the dependencies, including the voice packages;
3. creates `.env` and `config.local.yaml` from templates;
4. installs and starts Ollama, shows the detected hardware and the recommended tier, and downloads the models **after asking**;
5. requests location access for the weather;
6. runs the environment check.

Nothing outside `.venv` is upgraded. A step-by-step guide in German, including moving to a new
device and troubleshooting, is in **[docs/EINRICHTUNG.md](docs/EINRICHTUNG.md)**.

## Requirements

| | |
|---|---|
| **OS** | macOS 13+ (Apple Silicon recommended) or Windows 10/11 with the WebView2 runtime. Linux is not supported yet. |
| **Memory** | 8 GB RAM or more; the model tier adapts to the machine. |
| **Python** | 3.11 on Windows; 3.11–3.13 on macOS (3.12 verified). The setup offers to install it. |
| **Ollama** | Running on `127.0.0.1:11434`. The setup offers to install it. |
| **Optional** | Node.js and Chrome for browser control. |

## Model tiers

With `profile: auto` (the default) Jarvis picks a tier from the detected hardware: unified memory on
Apple Silicon, Nvidia VRAM (`nvidia-smi`) plus RAM on Windows. Without a usable GPU the tier is capped
at `small`.

| Tier | Models | Download | Intended for |
|---|---|---|---|
| `lite` | `qwen2.5:3b` | ~1.9 GB | 8 GB memory, older machines |
| `small` | `qwen2.5:7b` | ~4.7 GB | Mac 12–23 GB · Nvidia 6–11 GB · no GPU with 16 GB RAM or more |
| `mid` | `qwen2.5:14b` | ~9 GB | Mac 24–39 GB · Nvidia 12–23 GB |
| `large` | `gemma4:26b` (chat, tools), `qwen2.5:7b` (quick answers), `qwen4:35b-a3b` (reasoning) | ~56 GB | Mac 40 GB or more · Nvidia 24 GB or more **and** 48 GB RAM or more |
| `home` | `qwen2.5:3b`, `qwen2.5:7b` (heavy requests) | ~6.6 GB | Windows, 6 GB Nvidia GPU, cloned voice on the GPU (manual choice) |
| `dev` | `qwen3.5:0.8b` | ~1 GB | development |

Nvidia cards with less than 6 GB count as "no GPU". The former names `mac`, `mac-mid` and `mac-small`
still work as aliases for `large`, `mid` and `small`.

**Choosing a different tier:** run `./start_jarvis_mac.sh --models --choose`
(Windows: `.venv\Scripts\python.exe -m jarvis_core.setup_models --choose`). The choice is saved as
`profile:` in `config.local.yaml`. You can also edit that line by hand and load the models with
`./start_jarvis_mac.sh --models`.

> [!IMPORTANT]
> **Windows with the cloned voice (XTTS) on a 6–8 GB Nvidia card:** set `profile: home` in
> `config.local.yaml`. `auto` would pick `small` (`qwen2.5:7b`, 8k context), which together with XTTS
> overflows the graphics memory. The environment check points this out.

## Configuration

| File | Purpose | In Git |
|---|---|---|
| `config.yaml` | Shared settings: profiles, orb, voice, briefing, tools | yes |
| `config.local.yaml` | Settings for this device: fixed profile, weather place, music file, cloned voice, integrations | no |
| `.env` | Tokens and keys (GitHub, Home Assistant, Telegram …) | no |
| `.secrets/` | Google sign-in (Gmail, Calendar) | no |

`config.local.yaml` overrides `config.yaml`: mappings are merged, lists replaced. The template is
[`config.local.example.yaml`](config.local.example.yaml); `--check` shows whether a local file is active.
Restart Jarvis after changing the configuration.

## Usage

**macOS**

```sh
./start_jarvis_mac.sh                # app + voice daemon
./start_jarvis_mac.sh --daemon       # voice daemon only
./start_jarvis_mac.sh --cli "Lege einen Ordner Test an"   # terminal mode, confirmations asked inline
./start_jarvis_mac.sh --check        # environment and model check
./start_jarvis_mac.sh --models       # download missing models of the active tier (asks first)
```

**Windows**

```bat
start_jarvis.bat                     :: app, profile from config.yaml / config.local.yaml
start_jarvis.bat --profile dev       :: lightweight profile
start_jarvis.bat --debug             :: open the WebView developer tools
start_daemon.bat                     :: voice daemon (start it next to the app)
```

**Orb:** click to open or close the panel, drag to move, scroll to resize, right-click for the menu.

**Panel**

| Control | Function |
|---|---|
| **MIC** | Mutes the microphone completely (the audio stream is closed; no wake word, no recording). Survives restarts. |
| **NEU** | New chat: cancels running actions and speech, clears the history and the context meter. Voice: "Neuer Chat". |
| **KONTEXT** | Tokens used of the model's context window. Yellow from 70 %, red from 90 %; older history is trimmed automatically at ~70 %. |
| **■** | Stops all running actions and speech. |
| **Task list** | Every tool job runs as its own task. Each shows its current step and can be cancelled with ✕. |

**Voice commands** (in the chat or after "Hey Jarvis")

| Say | Effect |
|---|---|
| `Jarvis, wake up` / `Jarvis, wach auf` | Start-up animation, background music and a fresh daily briefing |
| `Jarvis, geh schlafen` | Standby: stops actions and music; the wake word stays active |
| `Jarvis, system reboot` / `Jarvis, system neustarten` | Restarts **only the Jarvis app**, not the computer |
| `Jarvis, Musik aus` | Stops the background music |
| `Was machst du gerade?` | Honest status of running tasks |
| `Brich Aufgabe 2 ab` / `Brich alles ab` | Cancels one task or all of them |
| `Wie wird das Wetter morgen?` | Weather forecast (Open-Meteo, no key needed) |

Only one app and one voice daemon can run at a time. Logs are in
`~/Library/Application Support/Jarvis/logs/` on macOS.

<details>
<summary><b>Start-up sequence, standby and background music</b></summary>

On start the interface builds up around the golden orb: the orb lights up, then frame, connecting
lines, side displays and check modules fade in one after another. The display follows the real checks
of interface, memory, local model, voice connection and daily briefing; unavailable services show up as
hints. 100 % means all checks are done, and each result stays visible. On restart the interface dims
before building up again. With "reduce motion" enabled in the system settings, the animations are skipped.

Standby is not the computer's sleep mode: if the computer is asleep or the microphone is muted, Jarvis
cannot hear voice commands.

**Your own music:** click **♫ MUSIK WÄHLEN** in the panel and choose a local audio file (MP3, WAV,
FLAC, OGG or AIFF). The file is not copied; the selection is stored in `experience.json` in the Jarvis
data folder. No music is downloaded or bundled. A fixed path per device can go into
`config.local.yaml` (`experience: {music_file: "~/Music/…"}`); a selection in the panel takes precedence.

The music volume is independent of the system volume and is lowered while Jarvis speaks or listens.
On wake-up it plays until the checks and the last spoken briefing line are done, then fades out.
Cancelling, standby or a lost connection stop it as well. Levels from 0 to 1 are set with
`experience.music_volume` and `experience.music_duck_volume`; `experience.startup_animation` and
`experience.startup_briefing` switch the sequence and the automatic briefing on or off.

**Preview without real services:** run `python -m jarvis_app.preview` and open the printed address
(e.g. `jarvis_app/ui/preview.html?open=1&nochat=1&experience=wake`). The preview uses demo data,
produces no speech, and can be replayed with "Noch einmal".

</details>

## Features in detail

### Daily briefing

Triggered by "wake up", the voice command "Briefing", the button in the panel or (optionally) a
double clap (`voice.clap_enabled`). Sources, each optional:

- **Weather** at your current location, see [Weather location](#weather-location).
- **GitHub issues:** set `briefing.github_repo: "owner/repo"` in `config.local.yaml`; for private
  repositories add a read-only token as `JARVIS_GITHUB_TOKEN` in `.env`.
- **Gmail** (read-only): put an OAuth client in `.secrets/credentials.json`, then run
  `python -m jarvis_core.briefing.gmail --login`.
- **System status** of the local machine.

A slow source never holds up the briefing; it is left out after a short timeout.

### Weather location

Weather in the briefing and in the chat uses the device's location from the operating system's
location services. There is **no IP-based lookup**.

- **macOS:** a small helper app, "Jarvis Standort", asks for location access. Allow it under
  System Settings → Privacy & Security → Location Services.
- **Windows:** enable Settings → Privacy → Location → "Let desktop apps access your location".

The setup asks once. To repeat that step, run `.venv/bin/python -m jarvis_core.location --setup`
(macOS) or `.venv\Scripts\python.exe -m jarvis_core.location --setup` (Windows).

A location is reused for up to 30 minutes. If a new lookup fails or is too slow (for example the first
briefing in the morning), Jarvis uses the last known location if it is less than 24 hours old.
Without any location Jarvis says so instead of guessing.

A fixed place takes precedence; to switch location lookup off entirely, set `auto: false`:

```yaml
# config.local.yaml
briefing:
  weather: { lat: 52.52, lon: 13.40, ort: "Berlin" }   # fixed place
  # weather: { auto: false }                           # no weather location at all
```

### Voice

The voice daemon provides the wake word (openWakeWord), German speech recognition (faster-whisper)
and speech output. Say **"Hey Jarvis"**, wait for the signal, then speak. Microphone, model, voice,
sensitivity and the follow-up window are set under `voice:` in `config.yaml`. Check the setup with
`.venv\Scripts\python.exe -m voice_daemon.selfcheck` (Windows).

Jarvis ignores its own voice coming back through the speakers (echo filter and a short quiet tail
after speaking). If port 8765 is taken, the app uses the next free port and the daemon finds it.

| `voice.tts_engine` | Voice | Notes |
|---|---|---|
| `auto` (default) | edge-tts | online, good German voices |
| `system` | macOS `say` | offline |
| `xtts` | cloned voice (Coqui XTTS) | local; on Apple Silicon use `xtts_device: cpu` (faster than real time; MPS is slower) |
| `voicebox` | cloned voice via a local [Voicebox](https://github.com/jamiepine/voicebox) server | falls back to edge-tts, then `say` |

<details>
<summary><b>Setting up a cloned voice</b></summary>

**XTTS:** install with `./start_jarvis_mac.sh --xtts`, then create the reference sample from your own
recording with `./start_jarvis_mac.sh --voice-ref "recording.mp3"`. It is written to
`voice_daemon/assets/jarvis_reference.wav` (not part of the repository). Without it Jarvis falls back to
edge-tts, then to `say`.

**Voicebox** (MIT-licensed local voice-cloning studio with a REST API): install and start the Voicebox
app, create a voice profile from your reference recording there, then set:

```yaml
voice:
  tts_engine: "voicebox"
  voicebox_profile: "Jarvis"      # profile name or id (empty = first profile)
  voicebox_engine: null           # optional engine choice inside Voicebox
```

Jarvis calls `POST http://127.0.0.1:17493/generate/stream` sentence by sentence, so the orb and
captions stay in sync. `--check` reports whether the server is reachable. German quality depends on
the engine chosen in Voicebox; listen to it in the Voicebox app first. The adapter is tested against a
local stand-in for the documented endpoints, not yet against a real Voicebox installation.

</details>

### Tools and safety

Jarvis can run terminal commands and scripts, manage files and folders, open apps, report system
information, control a separate Chrome profile through `chrome-devtools-mcp`, and work in bounded
multi-step tasks. Optional [tool extensions](docs/werkzeug-erweiterungen.md) add browser snapshots,
Git/GitHub, pytest and file checks, configured SSH diagnostics, CSV/Excel analysis, charts,
PDF/Word/Excel output, macOS Accessibility, saved workflows and stdio MCP servers
(`pip install -r requirements-tools.txt`).

- **Workspace:** `~/Jarvis` (change with `tools.workspace` or `JARVIS_WORKSPACE`). Reading works
  anywhere except protected paths (`~/.ssh`, Keychains, `.secrets`, `.env`, Jarvis data). Writing inside
  the workspace needs no confirmation.
- **Confirmation required:** deleting, `rm`/`mv`/`kill`/`sudo`, inline code, `git push`/`reset`,
  writes outside the workspace, raw shell syntax, creating calendar events and risky smart-home actions.
  The panel shows a card for the exact action; the confirmation is bound to that action only.
- **Untrusted content:** web pages, documents, files and command output are treated as data. After
  reading them, commands, memory changes, outgoing messages and smart-home actions need confirmation,
  so a malicious page cannot grant itself permissions.
- **Honest results:** success is reported only when the tool result confirms it. Commands run without a
  shell, with a timeout (default 60 s, max. 600 s), output limits and the stop button.
- **Admin commands** (`sudo …`) are confirmed in the panel and then run through the native macOS
  administrator dialog.

### Memory, documents, reminders

| Say | Effect |
|---|---|
| "Merk dir, dass …" / "Was weißt du über …" / "Vergiss …" | Facts and notes in SQLite; forgetting asks first |
| "Lies das Dokument Vertrag.pdf in meine Wissensbasis ein" | Indexes the document (MarkItDown → FastEmbed → Chroma) |
| "Was steht in meinen Dokumenten zur Kündigungsfrist?" | Answer with citations: `file — page/slide, section, lines` |
| "Erinnere mich morgen um 9 Uhr an …" / "jeden Montag um 8 Uhr …" | Reminders (APScheduler, persistent) |

Reminders are delivered only while Jarvis is running and the computer is awake; anything missed is
announced on the next start. The first document import downloads the embedding model (~1 GB, once).
Data lives in `~/Library/Application Support/Jarvis` on macOS.

Further skills: research with sources, exact maths (SymPy) and screen text recognition (Apple Vision on macOS).

### Automatic reasoning

On the `large` tier, complex chat and tool requests (analysis, planning, comparisons, coding,
multi-step tasks) go to `qwen4:35b-a3b` automatically; failed tool steps can escalate to it as well.
Short chat stays on the fast model, and direct commands (apps, weather, exact maths) bypass the LLM.
The panel shows "Jarvis denkt nach …"; the model's thinking is never spoken or saved as the answer.
The smaller tiers have no reasoning model. Requires Ollama 0.40.21 or later.

```yaml
reasoning:
  mode: "auto"        # auto | on | off
  max_tokens: 8192    # thinking + answer per call
  timeout_s: 240      # generation time budget
```

<details>
<summary><b>Details and limits</b></summary>

To use another local model, set `profiles.<profile>.reasoning` to its Ollama name and install it; the
environment check includes it. Missing models produce an `ollama pull` instruction instead of a silent
substitute.

Jarvis detects supported `think` controls through `/api/show` (boolean or named levels, preferring
`medium`) and omits unsupported settings. In tool tasks the thinking is kept in the active dialog and
discarded first when context runs short; tool results are never silently removed.

Running out of tokens or context and repeated identical tool calls are reported explicitly.
`tools.max_steps` counts individual tool attempts, with one final call allowed for a summary.
Generation time is checked while streaming and also caps HTTP read timeouts; cancelling closes the
stream at the next chunk. More reasoning costs time and does not guarantee correctness. Background:
[ADR 0005](docs/adr/0005-automatic-reasoning.md).

</details>

### Integrations

All integrations are off by default. Enable one with `integrations.<name>.enabled: true` (ideally in
`config.local.yaml`) and put its credentials in `.env`. Ask "Welche Integrationen sind eingerichtet?"
for the status.

| Integration | Credentials | Capabilities |
|---|---|---|
| Google Calendar | OAuth client in `.secrets/credentials.json`, then `python -m jarvis_core.integrations.services calendar-login` | read events, create events (confirmed) |
| Spotify | `JARVIS_SPOTIFY_CLIENT_ID`, redirect `http://127.0.0.1:8888/callback`, then `… services spotify-login` | playback control (Premium and an active device) |
| Home Assistant | `JARVIS_HA_URL`, `JARVIS_HA_TOKEN` | states and service calls |
| Telegram | `JARVIS_TELEGRAM_TOKEN`, `JARVIS_TELEGRAM_CHAT_ID` | send and receive in your own chat; can never confirm risky actions |
| Discord | `JARVIS_DISCORD_TOKEN`, `JARVIS_DISCORD_CHANNEL_ID` | send only |

Optional: SearXNG for research (`research.searxng_url`) and offline translation
(`pip install argostranslate`). Face recognition and WhatsApp are deliberately not implemented
(privacy, see [ADR 0004](docs/adr/0004-macos-und-werkzeugsteuerung.md)).

## macOS permissions

Grant only what you use. macOS asks on first use; the permission goes to the app that starts Jarvis
(e.g. Terminal), except location, which goes to the helper app "Jarvis Standort".

| Permission | Needed for | Where |
|---|---|---|
| Microphone | voice daemon | Privacy & Security → Microphone |
| Location Services | weather at your current location | Privacy & Security → Location Services |
| Screen & System Audio Recording | screen text recognition only | Privacy & Security → Screen & System Audio Recording |
| Notifications | reminder banners | System Settings → Notifications |
| Accessibility | optional `mac_ui_snapshot` / `mac_ui_action` (`extensions.mac_ui.enabled`) | Privacy & Security → Accessibility |
| Automation | not used | – |

## Privacy

- Language models, memory, documents and reminders run and stay **on your device**.
- The network is used for model downloads and for the features you use: weather (Open-Meteo),
  edge-tts voice output, research, browser control, GitHub issues and the integrations you enable.
- The location comes from the system's location services. It is used only for the weather and, on
  macOS, the system's place-name lookup. Logs contain the place name, never coordinates.
- Credentials live in `.env` and `.secrets/`, both excluded from Git and from Jarvis's own file tools.

## Project layout

```
jarvis_app/        desktop front end (pywebview), JS bridge, WebSocket server for the voice daemon
jarvis_core/       UI-independent core: config, hardware tiers, persona, router, Ollama client, chat,
                   location, briefing, tools/, memory/, integrations/, platform/ (macOS + Windows)
voice_daemon/      wake word, speech recognition, speech output, WebSocket link
config.yaml        shared settings
scripts/           Windows setup, model and code benchmarks
docs/              setup guide, architecture decisions (ADRs), design specs
tests/             pytest suite
```

App and voice daemon talk over a local WebSocket (`ws://127.0.0.1:8765`).

## Development

```sh
.venv/bin/python -m pytest -q                     # macOS
.venv\Scripts\python.exe -m pytest -q             # Windows
pytest -m "not integration"                       # skip tests that start the real Chrome DevTools server
```

The tests run isolated from the real data folder and the real location service. The interface can
be viewed without the app by opening `jarvis_app/ui/preview.html` in a browser (mocked bridge).
New tools follow the pattern in [docs/werkzeug-erweiterungen.md](docs/werkzeug-erweiterungen.md).

## Documentation

| Document | Content |
|---|---|
| [docs/EINRICHTUNG.md](docs/EINRICHTUNG.md) | Step-by-step setup and moving to a new device (German) |
| [docs/OFFENE-PUNKTE.md](docs/OFFENE-PUNKTE.md) | Roadmap and open items (German) |
| [docs/werkzeug-erweiterungen.md](docs/werkzeug-erweiterungen.md) | Tool extensions and how to add new tools (German) |
| [docs/adr](docs/adr) | Architecture decision records |
| [docs/superpowers/specs](docs/superpowers/specs) | Design specifications |
| [CONTEXT.md](CONTEXT.md) | Domain terms and project background |
