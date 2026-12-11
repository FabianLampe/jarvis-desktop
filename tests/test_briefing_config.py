from jarvis_core.config import load


def test_briefing_defaults():
    cfg = load(None)
    assert cfg.briefing.github_repo is None
    assert cfg.briefing.gmail_max >= 1
    assert cfg.briefing.weather_auto is True
    assert cfg.briefing.weather_lat is None and cfg.briefing.weather_lon is None


def test_briefing_from_yaml(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("profile: home\nbriefing:\n  github_repo: a/b\n  weather: {lat: 52.5, lon: 13.4, ort: Berlin}\n",
                 encoding="utf-8")
    cfg = load(p)
    assert cfg.briefing.github_repo == "a/b" and cfg.briefing.weather_ort == "Berlin"
    assert cfg.briefing.weather_lat == 52.5 and cfg.briefing.weather_lon == 13.4


import pytest  # noqa: E402

from jarvis_core.config import ConfigError  # noqa: E402


def _weather(tmp_path, weather):
    p = tmp_path / "c.yaml"
    p.write_text(f"profile: home\nbriefing:\n  weather:\n{weather}\n", encoding="utf-8")
    return load(p).briefing


@pytest.mark.parametrize("lat, lon", [("52,52", "13.4"), ("52.52", "13,40"), ("Berlin", "13.4"),
                                      ("'52.5 N'", "13.4"), ("true", "13.4"), ("[52]", "13.4")])
def test_bad_coordinates_give_clear_german_error(tmp_path, lat, lon):
    with pytest.raises(ConfigError) as e:
        _weather(tmp_path, f"    lat: {lat}\n    lon: {lon}")
    assert "briefing.weather.lat/lon müssen Zahlen mit Punkt sein, z. B. 52.52" in str(e.value)


def test_coordinates_out_of_range(tmp_path):
    with pytest.raises(ConfigError, match="zwischen -90 und 90"):
        _weather(tmp_path, "    lat: 152.5\n    lon: 13.4")


def test_coordinates_as_quoted_numbers_are_fine(tmp_path):
    b = _weather(tmp_path, "    lat: '52.52'\n    lon: 13")
    assert b.weather_lat == 52.52 and b.weather_lon == 13.0


@pytest.mark.parametrize("raw, expected", [("false", False), ("'false'", False), ("'False'", False),
                                           ("'nein'", False), ("'NEIN'", False), ("'ja'", True),
                                           ("'true'", True), ("true", True), ("no", False), ("", True)])
def test_auto_accepts_bool_and_words(tmp_path, raw, expected):
    assert _weather(tmp_path, f"    auto: {raw}").weather_auto is expected


@pytest.mark.parametrize("raw", ["'vielleicht'", "1", "'0'"])
def test_auto_rejects_other_values(tmp_path, raw):
    with pytest.raises(ConfigError, match="briefing.weather.auto muss true oder false sein"):
        _weather(tmp_path, f"    auto: {raw}")
