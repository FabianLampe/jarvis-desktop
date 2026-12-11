from unittest.mock import patch, MagicMock

from jarvis_core.briefing.weather import today


def _resp(payload):
    m = MagicMock()
    m.ok = True
    m.json.return_value = payload
    m.raise_for_status.return_value = None
    return m


def test_today_parses_open_meteo():
    payload = {"current": {"temperature_2m": 12.3, "weather_code": 3},
               "daily": {"temperature_2m_max": [15.0], "temperature_2m_min": [8.0]}}
    with patch("jarvis_core.briefing.weather.requests.get", return_value=_resp(payload)):
        w = today(53.55, 9.99)
    assert w["temp_now"] == 12 and w["temp_max"] == 15 and w["temp_min"] == 8
    assert "bewölkt" in w["text"].lower()


def test_today_handles_error():
    with patch("jarvis_core.briefing.weather.requests.get", side_effect=Exception("net")):
        w = today(0.0, 0.0)
    assert w is None


def test_today_failure_log_has_no_coordinates(caplog):
    import logging
    import requests
    err = requests.ConnectionError("HTTPSConnectionPool(host='api.open-meteo.com'): Max retries exceeded with url: "
                                   "/v1/forecast?latitude=53.0812&longitude=8.8071&current=temperature_2m")
    with caplog.at_level(logging.DEBUG), \
            patch("jarvis_core.briefing.weather.requests.get", side_effect=err):
        assert today(53.0812, 8.8071) is None
    assert "ConnectionError" in caplog.text
    assert "53.08" not in caplog.text and "8.80" not in caplog.text and "latitude" not in caplog.text


def test_debug_logging_keeps_urllib3_request_urls_out():
    import logging
    from jarvis_app.main import _configure_logging
    lg, root = logging.getLogger("urllib3"), logging.getLogger()
    old, root_level, root_handlers = lg.level, root.level, list(root.handlers)
    try:
        _configure_logging(True)
        assert lg.getEffectiveLevel() >= logging.INFO
    finally:
        lg.setLevel(old)
        root.setLevel(root_level)
        root.handlers[:] = root_handlers
