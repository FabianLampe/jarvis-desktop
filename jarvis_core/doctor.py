"""Umgebungsdiagnose:  python -m jarvis_core.doctor

Erkennt System, Python, Node, Ollama und prüft, ob die Modelle des aktiven Profils
installiert sind. Keine Annahmen über GPU/Modelle eines anderen Rechners."""
from __future__ import annotations

import importlib.util
import shutil
import sys
from typing import Optional

import requests

from . import config as core_config
from . import hardware, location
from . import setup_models
from .setup_models import installed_models, missing_models, profile_models
from .platform import current


def xtts_vram_hint(cfg, hw) -> Optional[str]:
    """Klonstimme (XTTS) auf einer Nvidia-Karte unter 9 GB: Sprachmodell + XTTS passen oft nicht zusammen."""
    engine = str(cfg.voice.get("tts_engine", "edge")).lower()
    if engine not in ("xtts", "auto") or not hw.vram_gb or hw.vram_gb >= 9 or cfg.profile.name == "home":
        return None
    return (f"  ⚠ Klonstimme (XTTS) und {cfg.profile.general} teilen sich {hw.vram_gb:.0f} GB Grafikspeicher — "
            "falls es stockt: `profile: home` in config.local.yaml eintragen")


def main() -> int:
    core_config.load_env_file()
    cfg = core_config.load(core_config.default_config_path())
    pf = current()
    info = pf.system_info()
    problems = 0
    print(f"J.A.R.V.I.S. — Umgebung ({pf.name})\n" + "=" * 46)
    for k in ("os_version", "macos", "chip", "arch", "cpu_cores", "ram_gb", "ram_free_gb", "gpu", "python", "node", "ollama"):
        if info.get(k) is not None:
            print(f"  {k:12} {info[k]}")
    if sys.version_info < (3, 11):
        print("  ✗ Python ≥ 3.11 nötig"); problems += 1
    if not info.get("node"):
        print("  ○ Node.js fehlt — Browser-Steuerung (npx chrome-devtools-mcp) nicht nutzbar")
    chrome = [c for c in pf.chrome_candidates() if shutil.which(c) or __import__("os").path.exists(c)]
    print(f"  chrome       {'gefunden' if chrome else 'nicht gefunden (Browser-Steuerung)'}")
    hw = hardware.detect()
    print(f"  Hardware     {hardware.describe(hw)}")
    print(f"  Empfehlung   Stufe {hardware.recommend_tier(hw)}")
    print(f"  Standort     {location.status_line(cfg)}")
    local = core_config.local_config_path(core_config.default_config_path())
    fixed = setup_models.fixed_local_profile(local)
    print(f"\nProfil: {cfg.profile.name}" + (" (fest in config.local.yaml)" if fixed else "")
          + (" · eigene Einstellungen: config.local.yaml" if local.is_file() else ""))
    if hint := xtts_vram_hint(cfg, hw):
        print(hint)
    from .tools.extension_utils import status_lines
    print("\nWerkzeug-Erweiterungen (lokaler Einrichtungsstatus):")
    for line in status_lines(cfg):
        print("  " + line)
    have = installed_models(cfg.ollama_host)
    if have is None:
        print(f"  ✗ Ollama unter {cfg.ollama_host} nicht erreichbar (App starten / `ollama serve`)"); problems += 1
    else:
        missing = missing_models(cfg, have)
        for m in profile_models(cfg):
            ok = m not in missing
            print(f"  {'✓' if ok else '✗'} {m}" + ("" if ok else f"   → ollama pull {m}"))
            problems += 0 if ok else 1
        if missing:
            print("  → alle fehlenden auf einmal: python -m jarvis_core.setup_models")
    vb = cfg.voice.get("voicebox_url", "http://127.0.0.1:17493")
    try:
        r = requests.get(vb.rstrip("/") + "/profiles", timeout=2)
        n = len(r.json()) if r.ok and isinstance(r.json(), list) else "?"
        print(f"\nVoicebox: erreichbar unter {vb} (Profile: {n}); aktiv nur mit voice.tts_engine: voicebox")
    except requests.RequestException:
        print(f"\nVoicebox: nicht erreichbar unter {vb} (optional; tts_engine: voicebox)")
    print("\nPython-Pakete:")
    for mod, label in (("webview", "pywebview"), ("chromadb", "chromadb"), ("fastembed", "fastembed"),
                       ("markitdown", "markitdown"), ("apscheduler", "apscheduler"), ("sympy", "sympy"),
                       ("trafilatura", "trafilatura"), ("faster_whisper", "faster-whisper (Sprache)"),
                       ("openwakeword", "openwakeword (Sprache)"), ("sounddevice", "sounddevice (Sprache)")):
        print(f"  {'✓' if importlib.util.find_spec(mod) else '✗'} {label}")
    for name, hint in pf.permission_hints().items():
        print(f"  ℹ {name}: {hint}")
    print(f"\nArbeitsordner: ~/Jarvis · Daten: {pf.data_dir()}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
