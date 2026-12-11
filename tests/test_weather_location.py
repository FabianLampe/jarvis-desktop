"""Wetter-Werkzeug und Briefing nutzen den Standort statt eines festen Ortes."""
import time
from dataclasses import replace

import pytest

from jarvis_core import location
from jarvis_core.briefing import aggregator
from jarvis_core.briefing.aggregator import BriefingService, build_script
from jarvis_core.location import UNKNOWN_HINT, Place
from jarvis_core.tools import weather_tools as wt
from jarvis_core.tools.registry import ToolContext, ToolError
from tests.test_small_features import FORECAST, Resp
from tests.tools_helpers import CFG


def _ctx(tmp_path):
    return ToolContext(cfg=CFG, data_dir=tmp_path)


BASE = {"datetime": "Freitag, 11. Dezember, 10:00 Uhr", "issues": None, "mails": None, "events": None,
        "calendar": False, "system": {}, "repo": None}


def test_briefing_without_place_says_how_to_fix():
    lines = build_script({**BASE, "weather": None, "place_known": False, "place_hint": UNKNOWN_HINT})
    assert UNKNOWN_HINT in lines
    assert not any("Das Wetter erreiche ich" in x for x in lines)
    # ohne mitgelieferten Hinweis: plattformneutral, nie der macOS-Text
    assert location.GENERIC_HINT in build_script({**BASE, "weather": None, "place_known": False})


def test_briefing_weather_sentence_grammar():
    w = {"temp_now": 3, "temp_max": 5, "temp_min": 1, "text": "klar"}
    assert "In Bremen ist es 3 Grad und klar, Höchstwert 5, Tiefstwert 1 Grad." in \
        build_script({**BASE, "weather": {**w, "ort": "Bremen"}})
    for ort in ({"ort": None}, {}):
        lines = build_script({**BASE, "weather": {**w, **ort}})
        assert "An Ihrem Standort ist es 3 Grad und klar, Höchstwert 5, Tiefstwert 1 Grad." in lines
        assert not any("In Ihrem" in x for x in lines)


def test_weather_tool_without_place_name_says_current_location(monkeypatch, tmp_path):
    monkeypatch.setattr(location, "resolve", lambda cfg, **k: Place(53.08, 8.8, None, "system"))
    monkeypatch.setattr(wt.requests, "get", lambda url, **k: Resp(FORECAST))
    res = wt.weather(_ctx(tmp_path), {})
    assert res.text.startswith("Aktueller Standort, heute:")


def test_briefing_known_place_without_weather_keeps_old_sentence():
    for extra in ({"place_known": True}, {}):
        lines = build_script({**BASE, "weather": None, **extra})
        assert "Das Wetter erreiche ich gerade nicht, Sir." in lines
        assert UNKNOWN_HINT not in lines


def test_weather_tool_uses_resolved_place(monkeypatch, tmp_path):
    monkeypatch.setattr(location, "resolve", lambda cfg, **k: Place(53.08, 8.8, "Bremen", "system"))
    seen = {}
    monkeypatch.setattr(wt.requests, "get", lambda url, **k: seen.update(k) or Resp(FORECAST))
    res = wt.weather(_ctx(tmp_path), {})
    assert res.text.startswith("Bremen, heute:")
    assert seen["params"]["latitude"] == 53.08


def test_weather_tool_without_place_raises_hint(monkeypatch, tmp_path):
    monkeypatch.setattr(location, "resolve", lambda cfg, **k: None)
    with pytest.raises(ToolError) as e:
        wt.weather(_ctx(tmp_path), {})
    assert location.unknown_hint(CFG) in str(e.value)


class _Named:
    def __init__(self, name):
        self.name = name


def _auto(on=True, **fixed):
    return replace(CFG, briefing=replace(CFG.briefing, weather_auto=on, weather_lat=fixed.get("lat"),
                                         weather_lon=fixed.get("lon")))


@pytest.mark.parametrize("os_name, long_part, short", [
    ("macos", "Ortungsdienste für „Jarvis Standort“ erlauben",
     "Standort unbekannt — Ortungsdienste für „Jarvis Standort“ erlauben"),
    ("windows", "Bitte unter Einstellungen → Datenschutz → Position den Zugriff für Desktop-Apps erlauben oder",
     "Standort unbekannt — Windows-Position für Desktop-Apps erlauben"),
    ("other", "Ihren Standort kenne ich nicht, Sir. Bitte in config.local.yaml unter briefing.weather einen Ort eintragen.",
     "Standort unbekannt — Ort in config.local.yaml eintragen"),
])
def test_unknown_hint_per_platform(monkeypatch, os_name, long_part, short):
    monkeypatch.setattr(location, "current", lambda: _Named(os_name))
    hint = location.unknown_hint(_auto())
    assert hint.startswith("Ihren Standort kenne ich nicht, Sir.") and long_part in hint
    assert hint.endswith("in config.local.yaml unter briefing.weather einen Ort eintragen.")
    assert location.unknown_hint(_auto(), short=True) == short
    if os_name != "macos":
        assert "Jarvis Standort" not in hint


@pytest.mark.parametrize("os_name", ["macos", "windows", "other"])
def test_unknown_hint_when_location_switched_off(monkeypatch, os_name):
    monkeypatch.setattr(location, "current", lambda: _Named(os_name))
    assert location.unknown_hint(_auto(False)) == ("Für das Wetter ist kein Ort eingetragen, Sir. "
                                                    "Bitte in config.local.yaml unter briefing.weather einen Ort eintragen.")
    assert location.unknown_hint(_auto(False), short=True) == "Kein Ort eingetragen (Ortung aus)"


def test_windows_weather_tool_and_briefing_use_windows_hint(monkeypatch, tmp_path):
    monkeypatch.setattr(location, "current", lambda: _Named("windows"))
    monkeypatch.setattr(location, "resolve", lambda cfg, **k: None)
    with pytest.raises(ToolError) as e:
        wt.weather(_ctx(tmp_path), {})
    assert "Desktop-Apps" in str(e.value) and "Jarvis Standort" not in str(e.value)
    data = _svc(monkeypatch, None, None).collect()
    lines = build_script(data)
    assert data["place_hint"] in lines and "Desktop-Apps" in data["place_hint"]


def test_briefing_hint_when_location_switched_off(monkeypatch):
    svc = _svc(monkeypatch, None, None)
    svc.cfg = replace(svc.cfg, briefing=replace(svc.cfg.briefing, weather_auto=False))
    lines = build_script(svc.collect())
    assert location.NO_PLACE_HINT in lines


def _svc(monkeypatch, place, repo):
    cfg = replace(CFG, briefing=replace(CFG.briefing, github_repo=repo))
    monkeypatch.setattr(location, "resolve", lambda c, **k: place)
    monkeypatch.setattr(aggregator.weather, "today", lambda lat, lon: {"temp_now": 1, "temp_max": 2, "temp_min": 0, "text": "klar"})
    svc = BriefingService(cfg, type("S", (), {"status": lambda self: {}})())
    svc._mails = lambda: None
    svc._events = lambda: None
    svc._calendar = lambda: None
    return svc


def test_collect_skips_issues_without_repo(monkeypatch):
    called = []
    monkeypatch.setattr(aggregator.github, "open_issues", lambda *a, **k: called.append(1) or [])
    data = _svc(monkeypatch, Place(1.0, 2.0, "Bremen", "system"), None).collect()
    assert not called and data["issues"] is None
    assert data["place_known"] is True and data["weather"]["ort"] == "Bremen"


def test_collect_with_repo_fetches_issues(monkeypatch):
    monkeypatch.setattr(aggregator.github, "open_issues", lambda *a, **k: [])
    assert _svc(monkeypatch, Place(1.0, 2.0, None, "system"), "a/b").collect()["issues"] == []


def test_collect_without_place_marks_unknown(monkeypatch):
    data = _svc(monkeypatch, None, None).collect()
    assert data["place_known"] is False and data["weather"] is None


def test_collect_does_not_wait_for_slow_locate(monkeypatch):
    """Langsame Ortung ohne Zwischenspeicher: „Wetter gerade nicht erreichbar“, kein Freigabe-Hinweis."""
    monkeypatch.setattr(aggregator, "SOURCE_TIMEOUT_S", 0.1)
    svc = _svc(monkeypatch, None, None)
    monkeypatch.setattr(location, "resolve", lambda c, **k: time.sleep(1.0))
    monkeypatch.setattr(location, "cached_place", lambda now=None: None)
    t0 = time.monotonic()
    data = svc.collect()
    assert time.monotonic() - t0 < 0.7
    assert data["place_known"] is True and data["weather"] is None and data["place_hint"] is None
    lines = build_script(data)
    assert "Das Wetter erreiche ich gerade nicht, Sir." in lines
    assert not any("Standort kenne ich nicht" in x for x in lines)


def test_slow_locate_uses_cached_place_younger_than_24h(monkeypatch):
    monkeypatch.setattr(aggregator, "SOURCE_TIMEOUT_S", 0.1)
    svc = _svc(monkeypatch, None, None)
    monkeypatch.setattr(location, "resolve", lambda c, **k: time.sleep(1.0))
    monkeypatch.setattr(location, "cached_place", lambda now=None: (Place(53.08, 8.8, "Bremen", "system"), 8 * 3600))
    seen = []
    monkeypatch.setattr(aggregator.weather, "today", lambda lat, lon, timeout=6.0: seen.append((lat, lon, timeout))
                        or {"temp_now": 4, "temp_max": 6, "temp_min": 1, "text": "klar"})
    t0 = time.monotonic()
    data = svc.collect()
    assert time.monotonic() - t0 < 0.7
    assert data["place_known"] is True and data["weather"]["ort"] == "Bremen"
    assert seen and seen[0][:2] == (53.08, 8.8) and 0 < seen[0][2] <= aggregator.FALLBACK_WEATHER_TIMEOUT_S
    assert "In Bremen ist es 4 Grad und klar, Höchstwert 6, Tiefstwert 1 Grad." in build_script(data)


def test_slow_locate_ignores_cache_older_than_24h(monkeypatch):
    monkeypatch.setattr(aggregator, "SOURCE_TIMEOUT_S", 0.1)
    svc = _svc(monkeypatch, None, None)
    monkeypatch.setattr(location, "resolve", lambda c, **k: time.sleep(1.0))
    monkeypatch.setattr(location, "cached_place",
                        lambda now=None: (Place(53.08, 8.8, "Bremen", "system"), location.FALLBACK_MAX_AGE_S + 1))
    monkeypatch.setattr(aggregator.weather, "today", lambda *a, **k: pytest.fail("kein Wetter für alten Ort"))
    data = svc.collect()
    assert data["place_known"] is True and data["weather"] is None


def test_resolve_none_gives_hint_not_unreachable(monkeypatch):
    data = _svc(monkeypatch, None, None).collect()
    assert data["place_known"] is False and data["place_hint"] == location.unknown_hint(CFG)
    lines = build_script(data)
    assert location.unknown_hint(CFG) in lines
    assert "Das Wetter erreiche ich gerade nicht, Sir." not in lines
