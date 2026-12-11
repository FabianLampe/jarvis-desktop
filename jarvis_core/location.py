"""Standort für Wetter & Co.: fester Ort aus der Config, sonst Systemortung mit kurzem Cache.

Koordinaten gehören nie ins Log, nur der Ortsname.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Callable, Optional

from .platform import current

log = logging.getLogger("jarvis.location")

CACHE_NAME = "standort.json"
MAX_AGE_S = 1800                 # so lange gilt eine Ortung als aktuell
FALLBACK_MAX_AGE_S = 24 * 3600   # so alt darf der Zwischenspeicher sein, wenn die Ortung scheitert
_LOCK = threading.Lock()  # eine Ortung zur Zeit; Zweitaufrufer warten und lesen den frischen Cache

_PRIVACY_PATH = {"macos": "Systemeinstellungen → Datenschutz & Sicherheit → Ortungsdienste",
                 "windows": "Einstellungen → Datenschutz → Position"}
_ENTER_PLACE = "in config.local.yaml unter briefing.weather einen Ort eintragen"
UNKNOWN_HINT = ("Ihren Standort kenne ich nicht, Sir. Bitte Ortungsdienste für „Jarvis Standort“ erlauben "
                f"oder {_ENTER_PLACE}.")  # macOS
GENERIC_HINT = f"Ihren Standort kenne ich nicht, Sir. Bitte {_ENTER_PLACE}."
_HINTS = {
    "macos": UNKNOWN_HINT,
    "windows": (f"Ihren Standort kenne ich nicht, Sir. Bitte unter {_PRIVACY_PATH['windows']} den Zugriff "
                f"für Desktop-Apps erlauben oder {_ENTER_PLACE}."),
    "other": GENERIC_HINT,
}
_SHORT_HINTS = {
    "macos": "Standort unbekannt — Ortungsdienste für „Jarvis Standort“ erlauben",
    "windows": "Standort unbekannt — Windows-Position für Desktop-Apps erlauben",
    "other": "Standort unbekannt — Ort in config.local.yaml eintragen",
}
NO_PLACE_HINT = f"Für das Wetter ist kein Ort eingetragen, Sir. Bitte {_ENTER_PLACE}."
NO_PLACE_SHORT = "Kein Ort eingetragen (Ortung aus)"


@dataclass(frozen=True)
class Place:
    lat: float
    lon: float
    name: Optional[str]
    source: str  # "config" | "system"


def place_label(place: Place) -> str:
    """Überschrift für eine Wetterangabe: Ortsname oder „Aktueller Standort“ (Windows liefert keinen Namen)."""
    return place.name or "Aktueller Standort"


def has_fixed_place(cfg) -> bool:
    b = cfg.briefing
    return b.weather_lat is not None and b.weather_lon is not None


def _os_name() -> str:
    name = getattr(current(), "name", "other")
    return name if name in _HINTS else "other"


def unknown_hint(cfg, *, short: bool = False) -> str:
    """Was tun, wenn resolve() keinen Ort liefert: je nach Plattform bzw. ausgeschalteter Ortung."""
    if not cfg.briefing.weather_auto and not has_fixed_place(cfg):
        return NO_PLACE_SHORT if short else NO_PLACE_HINT
    return (_SHORT_HINTS if short else _HINTS)[_os_name()]


def place_ready(cfg, now: Callable[[], float] = time.time) -> bool:
    """Ort ohne neue Ortung bekannt? (fester Ort oder Zwischenspeicher jünger als MAX_AGE_S)"""
    if has_fixed_place(cfg):
        return True
    if not cfg.briefing.weather_auto:
        return False
    cached = cached_place(now)
    return bool(cached and 0 <= cached[1] < MAX_AGE_S)


def _cache_path():
    return current().data_dir() / CACHE_NAME


def _read_cache(now: Callable[[], float]) -> Optional[tuple[Place, float]]:
    try:
        d = json.loads(_cache_path().read_text(encoding="utf-8"))
        name = d.get("name")
        place = Place(float(d["lat"]), float(d["lon"]), str(name) if name else None, "system")
        return place, now() - float(d["ts"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def cached_place(now: Callable[[], float] = time.time) -> Optional[tuple[Place, float]]:
    """Zwischengespeicherter Systemstandort samt Alter in Sekunden (egal wie alt), sonst None."""
    return _read_cache(now)


def _write_cache(place: Place, ts: float) -> None:
    try:
        path = _cache_path()
        tmp = path.with_name(f"{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
        tmp.write_text(json.dumps({"lat": place.lat, "lon": place.lon, "name": place.name, "ts": ts},
                                  ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        log.warning("Standort-Cache nicht schreibbar: %s", type(exc).__name__)


def resolve(cfg, *, now: Callable[[], float] = time.time, max_age_s: float = MAX_AGE_S,
            timeout_s: Optional[float] = None) -> Optional[Place]:
    b = cfg.briefing
    if has_fixed_place(cfg):
        return Place(float(b.weather_lat), float(b.weather_lon), b.weather_ort, "config")
    if not b.weather_auto:
        return None
    with _LOCK:
        return _resolve_system(now, max_age_s, timeout_s)


def _resolve_system(now: Callable[[], float], max_age_s: float, timeout_s: Optional[float] = None) -> Optional[Place]:
    cached = _read_cache(now)
    if cached and 0 <= cached[1] < max_age_s:
        return cached[0]
    try:
        r = current().locate() if timeout_s is None else current().locate(timeout_s=timeout_s)
    except Exception as exc:  # Ortung darf nie das Briefing/Wetter zum Absturz bringen
        log.warning("Ortung fehlgeschlagen: %s", type(exc).__name__)
        r = None
    if r:
        try:
            name = r.get("name")
            place = Place(float(r["lat"]), float(r["lon"]), str(name) if name else None, "system")
        except (KeyError, TypeError, ValueError):
            place = None
        if place:
            _write_cache(place, now())
            log.info("Standort: %s", place.name or "ohne Ortsnamen")
            return place
    if cached and 0 <= cached[1] < FALLBACK_MAX_AGE_S:
        log.info("Standort (Zwischenspeicher): %s", cached[0].name or "ohne Ortsnamen")
        return cached[0]
    return None


def status_line(cfg, now: Callable[[], float] = time.time) -> str:
    """Zeile für die Umgebungsprüfung. Liest nur den Cache, ortet nie (kein Dialog, keine Wartezeit)."""
    b = cfg.briefing
    if b.weather_lat is not None and b.weather_lon is not None:
        return f"fest: {b.weather_ort or f'{b.weather_lat}/{b.weather_lon}'}"
    if not b.weather_auto:
        return "aus"
    cached = cached_place(now)
    if cached:
        place, age = cached
        return f"automatisch: {place.name or 'erkannt'} (vor {max(0, int(age // 60))} min)"
    return "automatisch: noch unbekannt"


def _where_to_enable(os_name: str) -> str:
    if os_name == "macos":
        return f"{_PRIVACY_PATH['macos']} → „Jarvis Standort“"
    return f"{_PRIVACY_PATH['windows']} → „Desktop-Apps den Zugriff auf Ihre Position erlauben“"


def setup(cfg) -> int:
    """Einrichtung: Standort einmal ermitteln (löst auf dem Mac die Freigabe aus) und zwischenspeichern."""
    b = cfg.briefing
    if b.weather_lat is not None and b.weather_lon is not None:
        print(f"Standort: fester Ort in der Konfiguration ({b.weather_ort or 'ohne Namen'}) — keine Ortung nötig.")
        return 0
    if not b.weather_auto:
        print("Standort: Ortung ist in der Konfiguration ausgeschaltet (briefing.weather.auto: false).")
        return 0
    pf = current()
    attempts = 1
    if pf.name == "macos":
        try:
            from .platform.mac_location import ensure_app
            ensure_app(pf.data_dir())
        except Exception as exc:
            log.warning("Hilfs-App nicht vorbereitet: %s", type(exc).__name__)
        print("Bitte im macOS-Dialog „Erlauben“ wählen …")
        attempts = 2
    place = None
    for _ in range(attempts):
        place = resolve(cfg, max_age_s=0, timeout_s=60)
        if place:
            break
    if place:
        print(f"Standort: {place.name or 'erkannt'}")
        return 0
    print(unknown_hint(cfg))
    if pf.name in _PRIVACY_PATH:
        print(f"Freigabe: {_where_to_enable(pf.name)}")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    import argparse
    from . import config as core_config
    ap = argparse.ArgumentParser(prog="python -m jarvis_core.location")
    ap.add_argument("--setup", action="store_true", help="Standort ermitteln und Freigabe anstoßen")
    args = ap.parse_args(argv)
    if not args.setup:
        ap.print_help()
        return 0
    core_config.load_env_file()
    return setup(core_config.load(core_config.default_config_path()))


if __name__ == "__main__":
    raise SystemExit(main())
