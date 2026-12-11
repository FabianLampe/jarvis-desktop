"""Bündelt die Briefing-Quellen und erzeugt Dashboard-Daten + Sprech-Skript."""
from __future__ import annotations

import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Optional

from .. import location
from . import github, weather

log = logging.getLogger("jarvis.briefing")

SOURCE_TIMEOUT_S = 12
BRIEFING_BUDGET_S = 20            # Gesamtzeit fürs Wetter samt Ersatz aus dem Zwischenspeicher
FALLBACK_WEATHER_TIMEOUT_S = 6

_WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
_MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
           "September", "Oktober", "November", "Dezember"]


def _now_text(dt: Optional[datetime] = None) -> str:
    dt = dt or datetime.now()
    return f"{_WEEKDAYS[dt.weekday()]}, {dt.day}. {_MONTHS[dt.month - 1]}, {dt.hour} Uhr {dt.minute:02d}"


class BriefingService:
    """Sammelt alle Quellen parallel und fehlertolerant."""

    def __init__(self, cfg, sysmon):
        self.cfg = cfg
        self.sysmon = sysmon

    @staticmethod
    def _weather_at(place, **kw):
        w = weather.today(place.lat, place.lon, **kw)
        return {**w, "ort": place.name} if w else None  # ort None: „An Ihrem Standort …“

    def _place_weather(self):
        """Ort bestimmen und Wetter holen (im Thread-Pool, Ortung kann dauern) -> (Ort bekannt, Wetter|None)."""
        place = location.resolve(self.cfg)
        if place is None:
            return False, None
        return True, self._weather_at(place)

    def _weather_fallback(self, deadline: float):
        """Ortung/Wetter zu langsam (etwa erste Ortung nach der Nacht): Ort gilt nicht als unbekannt.
        Zwischenspeicher bis 24 h nutzen, sonst „Wetter gerade nicht erreichbar“."""
        if self.cfg.briefing.weather_auto and not location.has_fixed_place(self.cfg):
            cached = location.cached_place()
            left = min(FALLBACK_WEATHER_TIMEOUT_S, deadline - time.monotonic())
            if cached and 0 <= cached[1] < location.FALLBACK_MAX_AGE_S and left > 0.5:
                return True, self._weather_at(cached[0], timeout=left)
        return True, None

    def collect(self) -> dict[str, Any]:
        b = self.cfg.briefing
        token = os.environ.get("JARVIS_GITHUB_TOKEN")
        deadline = time.monotonic() + BRIEFING_BUDGET_S
        ex = ThreadPoolExecutor(max_workers=4)
        try:
            tasks = {
                "weather": ex.submit(self._place_weather),
                "mails": ex.submit(self._mails),
                "events": ex.submit(self._events),
            }
            if b.github_repo:
                tasks["issues"] = ex.submit(github.open_issues, b.github_repo, token, b.github_issue_limit)
            try:
                place_weather = tasks.pop("weather").result(timeout=SOURCE_TIMEOUT_S)
            except Exception as exc:  # noqa: BLE001 — nur der Typ: Meldungen könnten Koordinaten enthalten
                log.warning("Ortung/Wetter fürs Briefing zu langsam oder fehlgeschlagen: %s", type(exc).__name__)
                place_weather = None
            results = {k: self._safe(f) for k, f in tasks.items()}
        finally:  # nicht auf langsame Quellen (z. B. erste Ortung) warten; sie laufen im Hintergrund aus
            ex.shutdown(wait=False, cancel_futures=True)
        place_known, w = place_weather or self._weather_fallback(deadline)
        return {
            "datetime": _now_text(),
            "weather": w,
            "place_known": place_known,
            "place_hint": None if place_known else location.unknown_hint(self.cfg),
            "issues": results.get("issues"),
            "mails": results["mails"],
            "events": results["events"],
            "calendar": self._calendar() is not None,
            "system": self.sysmon.status(),
            "repo": b.github_repo,
        }

    def _mails(self):
        if not self.cfg.briefing.gmail_enabled:
            return None
        from . import gmail
        service = gmail.build_service()
        if service is None:
            return None
        return gmail.recent_unread(service, self.cfg.briefing.gmail_max)

    def _calendar(self):
        from ..integrations.services import GoogleCalendar
        g = GoogleCalendar(self.cfg.integrations.get("google_calendar"))
        return g if g.status(probe=False).state == "ready" else None

    def _events(self):
        g = self._calendar()
        if g is None:
            return None
        from ..integrations.services import today_events
        return today_events(g, self.cfg.reminders.timezone)

    @staticmethod
    def _safe(future):
        try:
            return future.result(timeout=SOURCE_TIMEOUT_S)
        except Exception as exc:  # noqa: BLE001
            log.warning("Briefing-Quelle fehlgeschlagen: %s", exc)
            return None


def build_script(data: dict) -> list[str]:
    """Deterministische deutsche Satzliste (Persona-Ton) — NICHT vom LLM."""
    s: list[str] = []
    s.append(f"Guten Tag, Sir. Es ist {data['datetime']}.")

    w = data.get("weather")
    if w:
        where = f"In {w['ort']}" if w.get("ort") else "An Ihrem Standort"
        s.append(f"{where} ist es {w['temp_now']} Grad und {w['text']}, "
                 f"Höchstwert {w['temp_max']}, Tiefstwert {w['temp_min']} Grad.")
    elif data.get("place_known", True):
        s.append("Das Wetter erreiche ich gerade nicht, Sir.")
    else:
        s.append(data.get("place_hint") or location.GENERIC_HINT)

    events = data.get("events")
    if events:
        n = len(events)
        s.append("Heute steht ein Termin an." if n == 1 else f"Heute stehen {n} Termine an.")
        for e in events[:4]:
            h, _, m = (e.get("time") or "").partition(":")
            when = f"Um {int(h)} Uhr{'' if m == '00' else ' ' + str(int(m))}" if h else "Ganztägig"
            s.append(f"{when}: {e['title']}.")
        if n > 4:
            s.append("Den Rest habe ich Ihnen im Kalender geöffnet.")
    elif events is not None:
        s.append("Heute stehen keine Termine im Kalender.")
    elif data.get("calendar"):
        s.append("Ihren Kalender erreiche ich gerade nicht, Sir.")

    mails = data.get("mails")
    if mails is None:
        s.append("Ihr Postfach erreiche ich gerade nicht, Sir.")
    elif not mails:
        s.append("Neue Nachrichten haben Sie keine.")
    else:
        s.append(f"Sie haben {len(mails)} neue Nachrichten.")
        for m in mails[:3]:
            s.append(f"Von {m['sender']}: {m['subject']}.")

    issues = data.get("issues")
    if issues is None and "repo" in data and not data["repo"]:
        pass  # kein Repository eingerichtet: nichts zu berichten
    elif issues is None:
        s.append("Zu GitHub erreiche ich gerade nichts, Sir.")
    elif not issues:
        s.append("Im Repository sind keine offenen Punkte.")
    else:
        s.append(f"Im Repository sind {len(issues)} offene Punkte.")
        for it in issues[:3]:
            s.append(f"Nummer {it['number']}: {it['title']}.")

    sysd = data.get("system") or {}
    if sysd:
        vram = sysd.get("vram")
        vram_txt = f", Grafikspeicher {vram} Prozent" if vram is not None else ""
        s.append(f"Das System läuft ruhig: Prozessor {sysd.get('cpu', 0)} Prozent, "
                 f"Arbeitsspeicher {sysd.get('ram', 0)} Prozent{vram_txt}.")

    s.append("Möchten Sie zu etwas mehr hören, Sir?")
    return s
