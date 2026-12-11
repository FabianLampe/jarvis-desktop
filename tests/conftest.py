"""Gemeinsame Test-Absicherungen."""
import os
import sys

import pytest

# Tests sehen nur die eingecheckte config.yaml, nie die gerätespezifische config.local.yaml.
os.environ["JARVIS_NO_LOCAL_CONFIG"] = "1"


@pytest.fixture(autouse=True)
def _no_real_browser(monkeypatch):
    # config.yaml enthält Startlinks (experience.open_on_start) — Tests öffnen nie echte Fenster.
    monkeypatch.setattr("webbrowser.open", lambda *a, **k: True)


@pytest.fixture(autouse=True)
def _no_real_data_dir_or_location(monkeypatch, tmp_path_factory):
    """Kein Test liest/schreibt den echten Jarvis-Datenordner (Standort-Cache, Logs, Datenbanken)
    und keiner startet die echte Hilfs-App „Jarvis Standort“ oder die echte Windows-Ortung.

    Abgefangen wird unterhalb von `locate()`: Tests der Ortung selbst (test_mac_location,
    test_platform_windows_location, test_location mit Attrappe) ersetzen dieselben Stellen gezielt
    oder rufen die Originalfunktionen direkt auf."""
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path_factory.mktemp("jarvis-data")))
    from jarvis_core.platform import mac_location
    monkeypatch.setattr(mac_location, "ensure_app", lambda data_dir, *a, **k: data_dir / "Jarvis Standort.app")
    monkeypatch.setattr(mac_location, "run_app", lambda app, *a, **k: None)
    # Import der WinRT-Ortung schlägt fehl ⇒ WindowsAdapter.locate() liefert None ohne Ortungsdienst.
    monkeypatch.setitem(sys.modules, "winrt.windows.devices.geolocation", None)


@pytest.fixture(autouse=True)
def _no_real_mac_processes(monkeypatch):
    """osascript/shortcuts/mdfind/… dürfen in Tests nie wirklich laufen — Tests ersetzen `_spawn` gezielt."""
    from jarvis_core.tools import mac_script

    def refuse(argv, timeout, stdin_text=None):
        raise AssertionError(f"Test startete einen echten Prozess: {argv[:3]}")
    monkeypatch.setattr(mac_script, "_spawn", refuse)
