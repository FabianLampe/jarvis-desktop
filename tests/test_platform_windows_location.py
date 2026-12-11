"""Windows-Ortung (WinRT) gegen eine Attrappe des winrt-Moduls."""

import asyncio
import sys
import types

from jarvis_core.platform.windows import WindowsAdapter


def _install_fake(monkeypatch, geolocator_cls):
    names = ["winrt", "winrt.windows", "winrt.windows.devices", "winrt.windows.devices.geolocation"]
    mods = {n: types.ModuleType(n) for n in names}
    mods[names[-1]].Geolocator = geolocator_cls
    for n in names:
        monkeypatch.setitem(sys.modules, n, mods[n])


def _position(lat, lon, acc):
    ns = types.SimpleNamespace
    return ns(coordinate=ns(point=ns(position=ns(latitude=lat, longitude=lon)), accuracy=acc))


def test_ohne_winrt_none(monkeypatch):
    for n in ["winrt", "winrt.windows", "winrt.windows.devices", "winrt.windows.devices.geolocation"]:
        monkeypatch.setitem(sys.modules, n, None)  # Import schlägt mit ImportError fehl
    assert WindowsAdapter().locate(1) is None


def test_liefert_position(monkeypatch):
    seen = {}

    class Geolocator:
        def __init__(self):
            self.desired_accuracy_in_meters = None
            seen["g"] = self

        async def get_geoposition_async(self):
            return _position(52.52, 13.405, 35.0)

    _install_fake(monkeypatch, Geolocator)
    out = WindowsAdapter().locate(5)
    assert out == {"lat": 52.52, "lon": 13.405, "accuracy_m": 35.0, "name": None}
    assert seen["g"].desired_accuracy_in_meters == 100


def test_zugriff_verweigert_none(monkeypatch):
    class Geolocator:
        async def get_geoposition_async(self):
            raise PermissionError("access denied")

    _install_fake(monkeypatch, Geolocator)
    assert WindowsAdapter().locate(5) is None


def test_oserror_beim_start_none(monkeypatch):
    class Geolocator:
        def get_geoposition_async(self):
            raise OSError("denied")

    _install_fake(monkeypatch, Geolocator)
    assert WindowsAdapter().locate(5) is None


def test_timeout_none(monkeypatch):
    class Geolocator:
        async def get_geoposition_async(self):
            await asyncio.sleep(5)

    _install_fake(monkeypatch, Geolocator)
    assert WindowsAdapter().locate(0.05) is None


def test_fehler_werden_als_warnung_ohne_details_geloggt(monkeypatch, caplog):
    import logging

    class Geolocator:
        async def get_geoposition_async(self):
            raise PermissionError("access denied at 52.52/13.405")

    _install_fake(monkeypatch, Geolocator)
    with caplog.at_level(logging.DEBUG):
        assert WindowsAdapter().locate(5) is None
    rec = [r for r in caplog.records if "Windows-Ortung" in r.getMessage()]
    assert rec and rec[0].levelno == logging.WARNING and "PermissionError" in rec[0].getMessage()
    assert "52.52" not in caplog.text


def test_timeout_wird_als_warnung_geloggt(monkeypatch, caplog):
    import logging

    class Geolocator:
        async def get_geoposition_async(self):
            await asyncio.sleep(5)

    _install_fake(monkeypatch, Geolocator)
    with caplog.at_level(logging.DEBUG):
        assert WindowsAdapter().locate(0.05) is None
    assert any(r.levelno == logging.WARNING and "Zeitüberschreitung" in r.getMessage() for r in caplog.records)


def test_fehlendes_winrt_bleibt_debug(monkeypatch, caplog):
    import logging
    for n in ["winrt", "winrt.windows", "winrt.windows.devices", "winrt.windows.devices.geolocation"]:
        monkeypatch.setitem(sys.modules, n, None)
    with caplog.at_level(logging.DEBUG):
        assert WindowsAdapter().locate(1) is None
    rec = [r for r in caplog.records if "winrt" in r.getMessage()]
    assert rec and all(r.levelno == logging.DEBUG for r in rec)
