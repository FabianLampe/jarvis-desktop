import json

from jarvis_core import config, location
from jarvis_core.location import Place


class FakeAdapter:
    def __init__(self, data_dir, result):
        self._dir, self.result, self.calls = data_dir, result, 0

    def data_dir(self):
        return self._dir

    def locate(self, timeout_s=30):
        self.calls += 1
        return self.result


def _cfg(tmp_path, weather="{auto: true}"):
    p = tmp_path / "c.yaml"
    p.write_text(f"profile: home\nbriefing:\n  weather: {weather}\n", encoding="utf-8")
    return config.load(p)


def _patch(monkeypatch, tmp_path, result):
    fake = FakeAdapter(tmp_path, result)
    monkeypatch.setattr(location, "current", lambda: fake)
    return fake


FIX = {"lat": 48.1, "lon": 11.5, "accuracy_m": 20, "name": "München"}


def test_fixed_place_wins(tmp_path, monkeypatch):
    fake = _patch(monkeypatch, tmp_path, FIX)
    cfg = _cfg(tmp_path, "{auto: false, lat: 52.5, lon: 13.4, ort: Berlin}")
    assert location.resolve(cfg) == Place(52.5, 13.4, "Berlin", "config")
    assert fake.calls == 0


def test_only_one_coordinate_is_not_fixed(tmp_path, monkeypatch):
    fake = _patch(monkeypatch, tmp_path, None)
    assert location.resolve(_cfg(tmp_path, "{auto: true, lat: 52.5}")) is None
    assert fake.calls == 1


def test_auto_off_returns_none(tmp_path, monkeypatch):
    fake = _patch(monkeypatch, tmp_path, FIX)
    assert location.resolve(_cfg(tmp_path, "{auto: false}")) is None
    assert fake.calls == 0


def test_resolve_caches_for_30_min(tmp_path, monkeypatch):
    fake = _patch(monkeypatch, tmp_path, FIX)
    cfg = _cfg(tmp_path)
    t = 1_000_000.0
    p = location.resolve(cfg, now=lambda: t)
    assert p == Place(48.1, 11.5, "München", "system") and fake.calls == 1
    assert location.resolve(cfg, now=lambda: t + 600) == p and fake.calls == 1
    location.resolve(cfg, now=lambda: t + 1900)
    assert fake.calls == 2
    data = json.loads((tmp_path / "standort.json").read_text(encoding="utf-8"))
    assert set(data) == {"lat", "lon", "name", "ts"}


def test_resolve_none_when_locate_fails(tmp_path, monkeypatch):
    fake = _patch(monkeypatch, tmp_path, None)
    cfg = _cfg(tmp_path)
    assert location.resolve(cfg, now=lambda: 5000.0) is None
    (tmp_path / "standort.json").write_text(
        json.dumps({"lat": 1.0, "lon": 2.0, "name": "Alt", "ts": 5000.0 - 7200}), encoding="utf-8")
    assert location.resolve(cfg, now=lambda: 5000.0) == Place(1.0, 2.0, "Alt", "system")
    (tmp_path / "standort.json").write_text(
        json.dumps({"lat": 1.0, "lon": 2.0, "name": "Alt", "ts": 5000.0 - 90000}), encoding="utf-8")
    assert location.resolve(cfg, now=lambda: 5000.0) is None
    assert fake.calls == 3


def test_corrupt_cache_is_missing(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path, FIX)
    (tmp_path / "standort.json").write_text("{kaputt", encoding="utf-8")
    assert location.cached_place() is None
    assert location.resolve(_cfg(tmp_path)).name == "München"


def test_cached_place_returns_age(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path, None)
    assert location.cached_place() is None
    (tmp_path / "standort.json").write_text(
        json.dumps({"lat": 1.0, "lon": 2.0, "name": None, "ts": 100.0}), encoding="utf-8")
    place, age = location.cached_place(now=lambda: 400.0)
    assert place == Place(1.0, 2.0, None, "system") and age == 300.0


def test_place_label_and_hint():
    assert location.place_label(Place(1, 2, "Köln", "system")) == "Köln"
    assert location.place_label(Place(1, 2, None, "system")) == "Aktueller Standort"
    assert location.UNKNOWN_HINT == ("Ihren Standort kenne ich nicht, Sir. Bitte Ortungsdienste für „Jarvis Standort“ "
                                     "erlauben oder in config.local.yaml unter briefing.weather einen Ort eintragen.")


def test_briefing_defaults_have_no_personal_values():
    cfg = config.load(None)
    assert cfg.briefing.github_repo is None and cfg.briefing.weather_auto and cfg.briefing.weather_ort is None
    assert cfg.briefing.weather_lat is None and cfg.briefing.weather_lon is None


def test_concurrent_resolve_locates_once(tmp_path, monkeypatch):
    import threading
    import time as _t

    class Slow(FakeAdapter):
        def locate(self, timeout_s=30):
            _t.sleep(0.2)
            return super().locate(timeout_s)

    fake = Slow(tmp_path, FIX)
    monkeypatch.setattr(location, "current", lambda: fake)
    cfg = _cfg(tmp_path)
    out = []
    ts = [threading.Thread(target=lambda: out.append(location.resolve(cfg))) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert fake.calls == 1
    assert len(out) == 2 and all(p == Place(48.1, 11.5, "München", "system") for p in out)


class NamedFake(FakeAdapter):
    name = "windows"


def test_status_line_variants(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path, None)
    assert location.status_line(_cfg(tmp_path, "{auto: false, lat: 52.5, lon: 13.4, ort: Berlin}")) == "fest: Berlin"
    assert location.status_line(_cfg(tmp_path, "{auto: false}")) == "aus"
    assert location.status_line(_cfg(tmp_path)) == "automatisch: noch unbekannt"
    (tmp_path / location.CACHE_NAME).write_text(
        json.dumps({"lat": 1, "lon": 2, "name": "Bremen", "ts": 1000}), encoding="utf-8")
    assert location.status_line(_cfg(tmp_path), now=lambda: 1300) == "automatisch: Bremen (vor 5 min)"


def test_setup_success_prints_name_not_coordinates(tmp_path, monkeypatch, capsys):
    fake = NamedFake(tmp_path, FIX)
    monkeypatch.setattr(location, "current", lambda: fake)
    assert location.setup(_cfg(tmp_path)) == 0
    out = capsys.readouterr().out
    assert "Standort: München" in out and "48.1" not in out
    assert location.cached_place() is not None


def test_setup_failure_prints_hint_and_exits_zero(tmp_path, monkeypatch, capsys):
    fake = NamedFake(tmp_path, None)
    monkeypatch.setattr(location, "current", lambda: fake)
    assert location.setup(_cfg(tmp_path)) == 0
    out = capsys.readouterr().out
    assert location.unknown_hint(_cfg(tmp_path)) in out and "Desktop-Apps" in out
    assert "Jarvis Standort" not in out  # Windows: kein Hinweis auf die macOS-Hilfs-App


def test_setup_skips_when_auto_off(tmp_path, monkeypatch, capsys):
    fake = NamedFake(tmp_path, FIX)
    monkeypatch.setattr(location, "current", lambda: fake)
    assert location.setup(_cfg(tmp_path, "{auto: false}")) == 0
    assert fake.calls == 0 and "ausgeschaltet" in capsys.readouterr().out
