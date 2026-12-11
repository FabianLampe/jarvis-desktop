"""Modelle des aktiven Profils einrichten:  python -m jarvis_core.setup_models [--yes] [--profile NAME] [--choose]

Zeigt, welche Ollama-Modelle das Profil braucht und welche fehlen, fragt einmal nach und lädt
sie dann über die lokale Ollama-API. Lädt nie ohne Zustimmung (--yes gilt als Zustimmung)."""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Callable

import requests

from . import config as core_config
from . import hardware

# Ungefähre Downloadgrößen (GB) für die Rückfrage; unbekannte Modelle ⇒ „?“
APPROX_GB = {
    "qwen2.5:3b": 1.9, "qwen2.5:7b": 4.7, "qwen2.5:14b": 9.0, "qwen2.5:32b": 19,
    "qwen3.5:0.8b": 1.0, "gemma4:26b": 16, "qwen3.8:27b": 18, "qwen3.6:35b": 23,
    "qwen4:35b-a3b": 35,
}


def profile_models(cfg: core_config.AppConfig) -> list[str]:
    p = cfg.profile
    return sorted({p.general, p.coder, p.agent_model, p.heavy, p.quick, p.reasoning} - {None})


def installed_models(host: str) -> list[str] | None:
    try:
        r = requests.get(host.rstrip("/") + "/api/tags", timeout=3)
        return [m["name"] for m in r.json().get("models", [])] if r.ok else None
    except (requests.RequestException, ValueError):
        return None


def is_installed(model: str, have: list[str]) -> bool:
    return any(h == model or (":" not in model and h.split(":")[0] == model) for h in have)


def missing_models(cfg: core_config.AppConfig, have: list[str]) -> list[str]:
    return [m for m in profile_models(cfg) if not is_installed(m, have)]


def wait_for_ollama(host: str, seconds: float = 30) -> list[str] | None:
    end = time.monotonic() + seconds
    while True:
        have = installed_models(host)
        if have is not None or time.monotonic() >= end:
            return have
        time.sleep(1)


def pull(host: str, model: str) -> bool:
    """Lädt ein Modell über POST /api/pull und zeigt den Fortschritt in einer Zeile."""
    last = ""
    try:
        with requests.post(host.rstrip("/") + "/api/pull", json={"model": model, "stream": True},
                           stream=True, timeout=(10, 600)) as r:
            if not r.ok:
                print(f"\n  ✗ {model}: HTTP {r.status_code} {r.text[:200]}")
                return False
            for line in r.iter_lines():
                if not line:
                    continue
                msg = json.loads(line)
                if msg.get("error"):
                    print(f"\n  ✗ {model}: {msg['error']}")
                    return False
                status = msg.get("status", "")
                total, done = msg.get("total"), msg.get("completed")
                text = f"{status} {done * 100 // total} %" if total and done else status
                if text != last:
                    print(f"\r  {model}: {text[:70]:<70}", end="", flush=True)
                    last = text
                if status == "success":
                    print()
                    return True
    except (requests.RequestException, ValueError) as exc:
        print(f"\n  ✗ {model}: {exc}")
        return False
    print()
    return last.startswith("success")

_PROFILE_LINE = re.compile(r"^profile:\s*(?P<v>[^#\r\n]*?)\s*(#.*)?$")


def tier_rows(cfg_path: Path) -> list[tuple[str, list[str], float | None]]:
    """Je Stufe: Name, benötigte Modelle, Summe der ungefähren Downloadgrößen (None bei unbekannten)."""
    rows = []
    for name in hardware.TIERS:
        models = profile_models(core_config.load(cfg_path, profile_override=name))
        known = [APPROX_GB[m] for m in models if m in APPROX_GB]
        rows.append((name, models, float(sum(known)) if len(known) == len(models) else None))
    return rows


def fixed_local_profile(local: Path) -> str | None:
    """Aktive (nicht auskommentierte) Top-Level-Zeile `profile:` in config.local.yaml, außer `auto`."""
    if not local.is_file():
        return None
    for line in local.read_text(encoding="utf-8").splitlines():
        m = _PROFILE_LINE.match(line)
        if m:
            value = m.group("v").strip().strip("'\"")
            return None if value in ("", "auto") else value
    return None


def write_local_profile(local: Path, name: str | None) -> None:
    """Setzt die aktive `profile:`-Zeile (None entfernt sie); übrige Zeilen und Kommentare bleiben unverändert."""
    text = local.read_text(encoding="utf-8") if local.is_file() else ""
    lines = text.splitlines(keepends=True)
    idx = next((i for i, ln in enumerate(lines) if _PROFILE_LINE.match(ln.rstrip("\r\n"))), None)
    if idx is None:
        if name is None:
            return
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines.append(f"profile: {name}\n")
    elif name is None:
        del lines[idx]
    else:
        lines[idx] = f"profile: {name}\n"
    local.write_text("".join(lines), encoding="utf-8")


def _gb(value: float | None) -> str:
    return "?" if value is None else f"~{value:.1f}".replace(".0", "").replace(".", ",") + " GB"


def print_table(recommended: str, rows) -> None:
    order = list(hardware.TIERS)
    for i, (name, models, gb) in enumerate(rows, 1):
        mark = "▸" if name == recommended else " "
        note = ("(empfohlen)" if name == recommended
                else "(zu groß für dieses Gerät)" if order.index(name) > order.index(recommended) else "")
        print(f"{mark} {i}  {name:<6} {' + '.join(models) or '-':<28} {_gb(gb):<9} {note}".rstrip())


def choose_tier(recommended: str, rows, ask: Callable[[], str]) -> str:
    """Enter ⇒ Empfehlung, Nummer ⇒ Stufe; größer als die Empfehlung nur nach Bestätigung."""
    def prompt(text: str) -> str:  # Frage ausgeben, Antwort ohne Argument holen (testbar ohne stdin)
        print(text, end="", flush=True)
        return ask().strip()

    names = [r[0] for r in rows]
    number = names.index(recommended) + 1
    for _ in range(3):
        answer = prompt(f"Stufe wählen [Enter = {number}]: ")
        if not answer:
            return recommended
        if not (answer.isdigit() and 1 <= int(answer) <= len(names)):
            continue
        pick = names[int(answer) - 1]
        if names.index(pick) > names.index(recommended):
            if prompt(f"{pick} ist für dieses Gerät zu groß. Trotzdem? [j/N] ").lower() not in ("j", "ja", "y", "yes"):
                return recommended
        return pick
    return recommended


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Ollama-Modelle des aktiven Profils laden")
    ap.add_argument("--yes", action="store_true", help="ohne Rückfrage laden")
    ap.add_argument("--profile", default=None, help="Profil statt config.yaml/auto")
    ap.add_argument("--choose", action="store_true", help="Stufe neu wählen (auch bei fester Stufe in config.local.yaml)")
    args = ap.parse_args(argv)
    cfg_path = core_config.default_config_path()
    profile = args.profile
    if profile is None:
        hw = hardware.detect()
        recommended = hardware.recommend_tier(hw)
        print(f"Erkannt: {hardware.describe(hw)}")
        local = core_config.local_config_path(cfg_path)
        fixed = fixed_local_profile(local)
        if (fixed is None or args.choose) and not args.yes and sys.stdin.isatty():
            rows = tier_rows(cfg_path)
            print_table(recommended, rows)
            pick = choose_tier(recommended, rows, input)
            if pick != recommended:
                write_local_profile(local, pick)
            elif fixed is not None and args.choose:
                write_local_profile(local, None)
            profile = pick
    cfg = core_config.load(cfg_path, profile_override=profile)
    ram = core_config.total_ram_gb()
    print(f"Profil: {cfg.profile.name}" + (f" (Arbeitsspeicher {ram:.0f} GB)" if ram else ""))
    have = wait_for_ollama(cfg.ollama_host, 30)
    if have is None:
        print(f"✗ Ollama unter {cfg.ollama_host} nicht erreichbar — Ollama-App starten, dann erneut versuchen.")
        return 1
    missing = missing_models(cfg, have)
    for m in profile_models(cfg):
        print(f"  {'✗' if m in missing else '✓'} {m}")
    if not missing:
        print("Alle Modelle sind vorhanden.")
        return 0
    known = [APPROX_GB[m] for m in missing if m in APPROX_GB]
    total = f"~{sum(known):.0f}" if len(known) == len(missing) else "?"
    if not args.yes:
        if not sys.stdin.isatty():
            print("Keine Rückfrage möglich (kein Terminal) — mit --yes erneut starten.")
            return 1
        answer = input(f"{len(missing)} Modell(e) laden, insgesamt {total} GB? [j/N] ").strip().lower()
        if answer not in ("j", "ja", "y", "yes"):
            print("Übersprungen. Später: " + " · ".join(f"ollama pull {m}" for m in missing))
            return 1
    ok = all([pull(cfg.ollama_host, m) for m in missing])
    print("Fertig." if ok else "Nicht alle Modelle wurden geladen — Befehl erneut ausführen.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
