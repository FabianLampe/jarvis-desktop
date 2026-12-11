#!/usr/bin/env bash
# J.A.R.V.I.S. unter macOS — Einrichtung, Diagnose, App, Sprach-Daemon, Textmodus.
#
#   ./start_jarvis_mac.sh --setup      komplette Einrichtung: Python, .venv + Pakete, Ollama, Modelle (fragt vorher)
#   ./start_jarvis_mac.sh --xtts       XTTS-Stimmklon installieren (coqui-tts, torch 2.8.0) in .venv
#   ./start_jarvis_mac.sh --qwen       Qwen3-TTS (MLX) in eigener .venv-qwen installieren
#   ./start_jarvis_mac.sh --voice-ref "Jarvis voice.mp3"   Referenz-WAV für die Jarvis-Stimme erzeugen
#   ./start_jarvis_mac.sh --mic        Mikrofon testen (Berechtigung, Pegel)
#   ./start_jarvis_mac.sh --check      Umgebung und Modelle prüfen
#   ./start_jarvis_mac.sh --models     fehlende Modelle des Profils laden (fragt vorher); mit --choose andere Stufe wählen
#   ./start_jarvis_mac.sh              Desktop-App + Sprach-Daemon gemeinsam starten (Daemon endet mit der App)
#   ./start_jarvis_mac.sh --app        nur die Desktop-App
#   ./start_jarvis_mac.sh --daemon     nur den Sprach-Daemon
#   ./start_jarvis_mac.sh --cli "Text" Auftrag ohne Oberfläche ausführen
#   weitere Argumente (--profile mac, --debug) gehen an die App
set -euo pipefail
cd "$(dirname "$0")"
VENV=".venv"
PY="$VENV/bin/python"

find_python() {
  for c in python3.12 python3.13 python3.11 python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if (3,11) <= sys.version_info[:2] < (3,14) else 1)'; then
      command -v "$c"; return 0
    fi
  done
  return 1
}

ask() {  # ask "Frage" → 0 bei j/ja
  local a; read -r -p "$1 [j/N] " a || return 1
  [[ "$a" =~ ^([jJyY]|ja|Ja|yes)$ ]]
}

ollama_up() { curl -fsS -m 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; }

setup_ollama() {
  if ollama_up; then echo "Ollama läuft."; return 0; fi
  if ! command -v ollama >/dev/null 2>&1 && [ ! -d /Applications/Ollama.app ]; then
    echo "Ollama (lokale Sprachmodelle) ist nicht installiert."
    if command -v brew >/dev/null 2>&1 && ask "Ollama jetzt mit Homebrew installieren?"; then
      brew install ollama && brew services start ollama || true
    else
      echo "Bitte Ollama von https://ollama.com/download installieren und starten."
      open "https://ollama.com/download" 2>/dev/null || true
      read -r -p "Danach Enter drücken … " _ || true
    fi
  fi
  ollama_up || { [ -d /Applications/Ollama.app ] && open -a Ollama; } || true
  for _ in $(seq 1 20); do ollama_up && break; sleep 1; done
  if ! ollama_up && command -v ollama >/dev/null 2>&1; then
    nohup ollama serve >/dev/null 2>&1 &
    for _ in $(seq 1 15); do ollama_up && break; sleep 1; done
  fi
  ollama_up && echo "Ollama läuft." || { echo "✗ Ollama antwortet nicht — App starten und --setup erneut ausführen."; return 1; }
}

case "${1:-}" in
  --setup)
    echo "== 1/5 Python"
    if ! BASE="$(find_python)"; then
      if command -v brew >/dev/null 2>&1 && ask "Python 3.12 fehlt. Mit Homebrew installieren?"; then
        brew install python@3.12 && BASE="$(find_python)"
      fi
      [ -n "${BASE:-}" ] || { echo "Python 3.11–3.13 nötig: https://www.python.org/downloads/macos/ (oder 'brew install python@3.12'), dann erneut starten."; exit 1; }
    fi
    echo "Python: $BASE"
    echo "== 2/5 Programmumgebung (.venv, nur in diesem Ordner)"
    [ -x "$PY" ] || "$BASE" -m venv "$VENV"
    "$PY" -m pip install --upgrade pip
    "$PY" -m pip install -r requirements.txt -r requirements-voice.txt
    echo "== 3/5 Eigene Einstellungen"
    [ -f .env ] || printf '# Zugangsdaten für Integrationen (nie einchecken) — siehe README\n' > .env
    if [ ! -f config.local.yaml ]; then cp config.local.example.yaml config.local.yaml; echo "config.local.yaml angelegt (eigene Einstellungen dieses Geräts)."; fi
    echo "== 4/5 Ollama und Sprachmodelle"
    if setup_ollama; then "$PY" -m jarvis_core.setup_models || true; fi
    "$PY" -m jarvis_core.location --setup || true
    command -v node >/dev/null 2>&1 || echo "Hinweis: Für die Browser-Steuerung Node.js installieren (https://nodejs.org oder 'brew install node')."
    echo "== 5/5 Prüfung"
    "$PY" -m jarvis_core.doctor || true
    echo; echo "Start: ./start_jarvis_mac.sh"
    ;;
  --models) shift; exec "$PY" -m jarvis_core.setup_models "$@" ;;
  --xtts)
    "$PY" -m pip install coqui-tts "transformers<5" "torch==2.8.0" "torchaudio==2.8.0"
    echo "XTTS installiert. In config.yaml: voice.tts_engine: xtts, voice.xtts_device: cpu"
    ;;
  --qwen)
    BASE="$(find_python)" || { echo "Python 3.11–3.13 nicht gefunden."; exit 1; }
    [ -x .venv-qwen/bin/python ] || "$BASE" -m venv .venv-qwen
    .venv-qwen/bin/python -m pip install mlx-audio soundfile numpy scipy
    echo "Qwen3-TTS (MLX) installiert. Das Modell (~4 GB) lädt beim ersten Sprechen."
    ;;
  --voice-ref) shift; exec "$PY" -m voice_daemon.prepare_voice "$@" ;;
  --mic)    exec "$PY" -m voice_daemon.miccheck ;;
  --check)  exec "$PY" -m jarvis_core.doctor ;;
  --daemon) shift; exec "$PY" -m voice_daemon.main "$@" ;;
  --cli)    shift; exec "$PY" -m jarvis_core.cli "$@" ;;
  --app)
    shift
    [ -x "$PY" ] || { echo "Zuerst: ./start_jarvis_mac.sh --setup"; exit 1; }
    exec "$PY" -m jarvis_app.main "$@"
    ;;
  *)
    [ -x "$PY" ] || { echo "Zuerst: ./start_jarvis_mac.sh --setup"; exit 1; }
    # Daemon im Hintergrund; läuft schon einer, beendet sich der neue sofort (Singleton).
    "$PY" -m voice_daemon.main &
    DAEMON=$!
    trap 'kill "$DAEMON" 2>/dev/null || true' EXIT
    # Kein exec: das Skript muss den Daemon nach dem App-Ende aufräumen.
    # Ein Jarvis-Neustart (os.execv) behält die PID, das Warten läuft also weiter.
    "$PY" -m jarvis_app.main "$@"
    ;;
esac
