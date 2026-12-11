"""Smoke-Test der Bridge-JSON-Verträge (ohne echtes Fenster/Ollama)."""

import json
import time

import pytest

from jarvis_core.config import AppConfig, Profile
from jarvis_app.bridge import Bridge

HOME = Profile(name="home", general="g3", coder="c3", heavy="h7", gpu_monitor=False)


class FakeChat:
    def __init__(self):
        self.history = []

    def send(self, text, force_7b=False, model_override=None):
        yield {"type": "route", "lane": "general", "model": "g3", "reason": "Test",
               "heavy_requested": False, "heavy_unavailable": False}
        yield {"type": "state", "value": "think"}
        yield {"type": "state", "value": "speak"}
        yield {"type": "token", "content": 'Zeile mit "Anführungszeichen"\nund Umbruch'}
        yield {"type": "done", "tps": 87.0, "text": "…"}
        yield {"type": "state", "value": "idle"}

    def reset(self):
        self.history.clear()

    def remember_exchange(self, user, assistant):
        self.history.extend([{"role": "user", "content": user}, {"role": "assistant", "content": assistant}])

    def context_info(self):
        return {"used": 0, "total": 8192, "pct": 0, "messages": len(self.history), "source": "geschätzt", "model": "g3"}


class FakeWindow:
    def __init__(self):
        self.js_calls: list[str] = []

    def evaluate_js(self, script):
        self.js_calls.append(script)


class FakeHub:
    def __init__(self):
        self.spoken: list[str] = []
        self.connected = False

    def start(self, **kwargs):
        pass

    def say(self, text, completion_id=None):
        self.spoken.append(text)
        return True

    def push_to_talk(self):
        return False

    def stop_speaking(self):
        return False


def make_bridge(tmp_path):
    cfg = AppConfig(profile=HOME)
    b = Bridge(cfg, chat=FakeChat(), hub=FakeHub(),
               layout_path=tmp_path / "layout.json")
    b._window = FakeWindow()
    return b


def wait_for(pred, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.01)
    return False


def test_request_briefing_renders_and_speaks(tmp_path):
    b = make_bridge(tmp_path)

    class FakeBriefing:
        def collect(self):
            return {"datetime": "heute", "weather": None, "mails": [], "issues": [],
                    "system": {"cpu": 1, "ram": 2, "vram": None}, "repo": "a/b"}

    b._briefing = FakeBriefing()
    b.request_briefing()
    assert wait_for(lambda: any("jarvis.onBriefing" in c for c in b._window.js_calls))
    # ohne Daemon: Skript geht als Token ins Panel
    assert wait_for(lambda: any("onToken" in c for c in b._window.js_calls))


def test_browser_intent_routes_to_agent(tmp_path):
    b = make_bridge(tmp_path)
    actions = []

    class FakeAgent:
        def run(self, text):
            actions.append(text)
            yield {"type": "action", "text": "Ich öffne YouTube, Sir."}
            yield {"type": "done", "text": "Ich öffne YouTube, Sir."}

    b._browser_agent = FakeAgent()
    b._daemon_utterance("Öffne YouTube")
    assert wait_for(lambda: actions == ["Öffne YouTube"])
    assert wait_for(lambda: bool(b._hub.spoken))


def test_non_browser_message_uses_chat(tmp_path):
    b = make_bridge(tmp_path)
    called = []

    class FakeAgent:
        def run(self, text):
            called.append(text)
            yield {"type": "done", "text": "x"}

    b._browser_agent = FakeAgent()
    b.send_message("Wie spät ist es?", False)
    assert wait_for(lambda: any('onState("idle"' in c for c in b._window.js_calls))
    assert called == []  # kein Browser-Intent → ChatService, nicht der Agent


def test_send_message_streams_contract_calls(tmp_path):
    b = make_bridge(tmp_path)
    res = b.send_message("Status?", False)
    sid = res["stream_id"]
    assert sid == "s1"

    calls = b._window.js_calls
    # onState("idle") ist das letzte Ereignis des Streams
    assert wait_for(lambda: any('onState("idle"' in c for c in calls))
    joined = "\n".join(calls)
    assert f'jarvis.onToken("{sid}"' in joined
    assert 'jarvis.onState("think"' in joined and 'jarvis.onState("idle"' in joined
    # Token-Inhalt ist JSON-escaped (kein rohes Newline im Skript)
    token_call = next(c for c in calls if "onToken" in c)
    assert "\n" not in token_call and "Anf\\u00fchrungszeichen" in token_call


def test_empty_message_is_ignored(tmp_path):
    b = make_bridge(tmp_path)
    assert b.send_message("   ", False) == {"stream_id": None}
    assert b._window.js_calls == []


def test_status_and_config_are_json_serializable(tmp_path):
    b = make_bridge(tmp_path)
    status = b.get_status()
    config = b.get_config()
    json.dumps(status), json.dumps(config)
    assert status["heavy"] == "BEREIT" and status["heavy_available"] is True
    assert config["heavy_available"] is True
    assert config["orb"]["seed"] == 5 and config["orb_px"] == 240


def test_voice_utterance_shows_user_line_and_speaks_back(tmp_path):
    b = make_bridge(tmp_path)
    b._daemon_utterance("Wie ist der Status?")
    assert wait_for(lambda: b._hub.spoken)
    # gestreamte Antwort wird (satzweise) vorgelesen — hier ein einziger Block ohne Satzende
    assert wait_for(lambda: b._hub.spoken == ['Zeile mit "Anführungszeichen"\nund Umbruch'])
    joined = "\n".join(b._window.js_calls)
    assert 'jarvis.onUserMessage("Wie ist der Status?")' in joined


def test_typed_message_is_not_spoken(tmp_path):
    b = make_bridge(tmp_path)
    b.send_message("Status?", False)
    assert wait_for(lambda: any('"done"' in c for c in b._window.js_calls))
    assert b._hub.spoken == []


def test_layout_roundtrip(tmp_path):
    b = make_bridge(tmp_path)

    class W(FakeWindow):
        x, y, width, height = 100, 200, 360, 360

    b._window = W()
    b._write_layout()
    fresh = Bridge(AppConfig(profile=HOME), chat=FakeChat(),
                   layout_path=tmp_path / "layout.json")
    layout = fresh.load_layout()
    assert layout["cx"] == 100 + 360 // 2 and layout["cy"] == 200 + 360 // 2
    assert layout["orb_px"] == 240


# ------------------------------------------------ Fenster bleibt auf dem Bildschirm

from jarvis_app.bridge import GAP, PANEL_MIN_H, PANEL_W, _zone, fit_rect

AREA = (0, 33, 1728, 990)   # MacBook: Menüleiste oben 33 px, Dock unten 94 px


def test_fit_rect_keeps_window_inside_area():
    assert fit_rect(196, 410, 936, 780, AREA) == (196, 243, 936, 780)   # unten raus → hochschieben
    assert fit_rect(196, -240, 936, 780, AREA) == (196, 33, 936, 780)   # unter die Menüleiste → runter
    assert fit_rect(1500, 100, 936, 780, AREA) == (792, 100, 936, 780)  # rechts raus → nach links
    assert fit_rect(0, 0, 936, 1200, AREA) == (0, 33, 936, 990)         # zu hoch → kürzen


class GeoWindow(FakeWindow):
    """Fenster-Attrappe, die resize/move sofort übernimmt (wie pywebview nach dem Hauptthread)."""

    def __init__(self, x, y, w, h):
        super().__init__()
        self.x, self.y, self.width, self.height = x, y, w, h

    def resize(self, w, h):
        self.width, self.height = w, h

    def move(self, x, y):
        self.x, self.y = x, y


def _geo_bridge(tmp_path, cx, cy):
    b = make_bridge(tmp_path)
    zone = _zone(b._orb_px)
    b._window = GeoWindow(cx - zone // 2, cy - zone // 2, zone, zone)
    b._work_area = lambda: AREA
    return b, zone


def test_panel_near_bottom_stays_fully_visible_and_orb_returns(tmp_path):
    b, zone = _geo_bridge(tmp_path, 376, 800)
    b.toggle_panel()
    w = b._window
    ax, ay, aw, ah = AREA
    assert (w.width, w.height) == (zone + GAP + PANEL_W, PANEL_MIN_H)
    assert w.y >= ay and w.y + w.height <= ay + ah
    assert w.x >= ax and w.x + w.width <= ax + aw
    b.toggle_panel()
    assert (w.x + zone // 2, w.y + zone // 2) == (376, 800)   # Orb wieder am alten Platz


def test_panel_on_small_screen_is_shortened(tmp_path):
    b, _ = _geo_bridge(tmp_path, 300, 300)
    b._work_area = lambda: (0, 25, 1280, 700)
    b.toggle_panel()
    assert b._window.height == 700 and b._window.y == 25


def test_panel_dragged_while_open_closes_at_new_place(tmp_path):
    b, zone = _geo_bridge(tmp_path, 376, 423)
    b.toggle_panel()
    b._window.move(b._window.x + 100, b._window.y + 50)   # Nutzer zieht das offene Fenster
    expected = (b._window.x + zone // 2, b._window.y + b._window.height // 2)
    b.toggle_panel()
    assert (b._window.x + zone // 2, b._window.y + zone // 2) == expected


# ------------------------------------------------ Standort: Vorabortung & Füllsätze

class _Event:
    def __iadd__(self, fn):
        return self


def test_on_started_prewarms_location_in_background(tmp_path, monkeypatch):
    import dataclasses
    import threading
    from jarvis_core import location
    b = make_bridge(tmp_path)
    b._cfg = dataclasses.replace(b._cfg, tools=dataclasses.replace(b._cfg.tools, enabled=False))
    calls, release = [], threading.Event()
    monkeypatch.setattr(location, "resolve", lambda cfg, **k: calls.append(cfg) or release.wait(5))
    win = FakeWindow()
    win.events = type("E", (), {"closing": _Event()})()
    t0 = time.monotonic()
    try:
        b.on_started(win)
        assert time.monotonic() - t0 < 1.0          # blockiert die Oberfläche nicht
        assert wait_for(lambda: calls == [b._cfg])
    finally:
        release.set()
        b._stop.set()


def test_prewarm_location_swallows_errors(tmp_path, monkeypatch):
    from jarvis_core import location

    def boom(cfg, **k):
        raise RuntimeError("lat=53.08")
    monkeypatch.setattr(location, "resolve", boom)
    make_bridge(tmp_path)._prewarm_location()       # keine Ausnahme


def test_weather_filler_never_triggers_a_locate(tmp_path, monkeypatch):
    from jarvis_core import location
    from jarvis_core.tools import weather_tools
    from jarvis_core.tools.registry import ToolResult
    b = make_bridge(tmp_path)
    b._runtime = lambda: type("R", (), {"ctx": None})()
    monkeypatch.setattr(location, "resolve", lambda *a, **k: pytest.fail("Füllsatz darf nicht orten"))
    monkeypatch.setattr(weather_tools, "weather", lambda ctx, a: ToolResult(True, "Bremen, heute: klar."))
    assert b._weather_for_filler() is None                       # kein Zwischenspeicher
    monkeypatch.setattr(location, "cached_place",
                        lambda now=None: (location.Place(1.0, 2.0, "Bremen", "system"), location.MAX_AGE_S + 5))
    assert b._weather_for_filler() is None                       # zu alt: auch kein Füllsatz
    monkeypatch.setattr(location, "cached_place",
                        lambda now=None: (location.Place(1.0, 2.0, "Bremen", "system"), 60.0))
    assert b._weather_for_filler() == "Bremen, heute: klar."     # frisch: Wetter aus dem Zwischenspeicher


def test_weather_filler_with_fixed_place(tmp_path, monkeypatch):
    import dataclasses
    from jarvis_core import location
    from jarvis_core.tools import weather_tools
    from jarvis_core.tools.registry import ToolResult
    b = make_bridge(tmp_path)
    b._cfg = dataclasses.replace(b._cfg, briefing=dataclasses.replace(b._cfg.briefing, weather_lat=52.5, weather_lon=13.4))
    b._runtime = lambda: type("R", (), {"ctx": None})()
    monkeypatch.setattr(weather_tools, "weather", lambda ctx, a: ToolResult(True, "Berlin, heute: klar."))
    assert b._weather_for_filler() == "Berlin, heute: klar."
    b._cfg = dataclasses.replace(b._cfg, briefing=dataclasses.replace(
        b._cfg.briefing, weather_lat=None, weather_lon=None, weather_auto=False))
    monkeypatch.setattr(location, "cached_place", lambda now=None: (location.Place(1.0, 2.0, "X", "system"), 1.0))
    assert b._weather_for_filler() is None                       # Ortung aus: nie Füllwetter
