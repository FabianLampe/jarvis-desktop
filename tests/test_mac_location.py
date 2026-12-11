import json
import os
import plistlib
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="nur macOS")

from jarvis_core.platform.mac_location import ensure_app, run_app  # noqa: E402


def test_ensure_app_builds_bundle(tmp_path):
    app = ensure_app(tmp_path, python=Path("/usr/bin/python3"))
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    assert info["CFBundleIdentifier"] == "local.jarvis.standort" and info["LSUIElement"] is True
    assert "NSLocationWhenInUseUsageDescription" in info
    assert (app / "Contents/Resources/python").read_text().strip() == "/usr/bin/python3"
    assert os.access(app / "Contents/MacOS/jarvis-standort", os.X_OK)


def test_ensure_app_rebuilds_on_new_python(tmp_path):
    ensure_app(tmp_path, python=Path("/usr/bin/python3"))
    app = ensure_app(tmp_path, python=Path("/opt/x/python"))
    assert (app / "Contents/Resources/python").read_text().strip() == "/opt/x/python"


def test_run_app_returns_none_on_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "err"))
    assert run_app(tmp_path / "x.app", timeout_s=1) is None


def test_run_app_returns_none_on_timeout(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise subprocess.TimeoutExpired("open", 1)
    monkeypatch.setattr(subprocess, "run", boom)
    assert run_app(tmp_path / "x.app", timeout_s=1) is None


def test_run_app_reads_json(tmp_path, monkeypatch):
    def fake(argv, **k):
        Path(argv[-1]).write_text(json.dumps({"ok": True, "lat": 1.0}))
        return subprocess.CompletedProcess(argv, 0, "", "")
    monkeypatch.setattr(subprocess, "run", fake)
    assert run_app(tmp_path / "x.app") == {"ok": True, "lat": 1.0}


def test_mac_locate_only_on_ok(tmp_path, monkeypatch):
    from jarvis_core.platform import mac as macmod
    ad = macmod.MacAdapter()
    monkeypatch.setattr(ad, "data_dir", lambda: tmp_path)
    import jarvis_core.platform.mac_location as ml
    monkeypatch.setattr(ml, "ensure_app", lambda d: tmp_path / "a.app")
    monkeypatch.setattr(ml, "run_app", lambda app, timeout_s=30: {
        "ok": True, "lat": 1.0, "lon": 2.0, "accuracy_m": 50, "name": "Bremen", "extra": 1})
    assert ad.locate() == {"lat": 1.0, "lon": 2.0, "accuracy_m": 50, "name": "Bremen"}
    monkeypatch.setattr(ml, "run_app", lambda app, timeout_s=30: {"ok": False, "error": "denied"})
    assert ad.locate() is None


def test_ensure_app_codesign_failure_leaves_no_bundle(tmp_path, monkeypatch):
    from jarvis_core.platform.base import PlatformError
    real = subprocess.run

    def fake(argv, **k):
        if argv[0] == "codesign":
            return subprocess.CompletedProcess(argv, 1, "", "boom")
        return real(argv, **k)
    monkeypatch.setattr(subprocess, "run", fake)
    with pytest.raises(PlatformError):
        ensure_app(tmp_path, python=Path("/usr/bin/python3"))
    assert not (tmp_path / "Jarvis Standort.app").exists()
    monkeypatch.setattr(subprocess, "run", real)
    assert (ensure_app(tmp_path, python=Path("/usr/bin/python3")) / "Contents/Info.plist").exists()


def test_ensure_app_without_command_line_tools_copies_prebuilt_launcher(tmp_path, monkeypatch):
    import jarvis_core.platform.mac_location as ml
    monkeypatch.setattr(ml, "_has_compiler", lambda: False)
    real = subprocess.run

    def no_clang(argv, **k):
        assert "clang" not in os.path.basename(str(argv[0])), "clang-Platzhalter darf nicht starten"
        return real(argv, **k)
    monkeypatch.setattr(subprocess, "run", no_clang)
    copied = []
    real_copy = ml.shutil.copy2
    monkeypatch.setattr(ml.shutil, "copy2", lambda src, dst: copied.append((Path(src), Path(dst))) or real_copy(src, dst))
    app = ensure_app(tmp_path, python=Path("/usr/bin/python3"))
    exe = app / "Contents/MacOS/jarvis-standort"
    assert copied == [(Path(ml.__file__).parent / "launcher", exe)]   # (codesign ändert danach die Bytes)
    assert os.access(exe, os.X_OK)
    assert (app / "Contents/Info.plist").exists()
    assert (app / "Contents/Resources/python").read_text().strip() == "/usr/bin/python3"
    assert (app / "Contents/Resources/script").read_text().strip().endswith("locate.py")


def test_has_compiler_checks_xcode_select(monkeypatch):
    import jarvis_core.platform.mac_location as ml
    seen = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: seen.append(argv) or subprocess.CompletedProcess(argv, 2))
    assert ml._has_compiler() is False and seen == [["xcode-select", "-p"]]
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: subprocess.CompletedProcess(argv, 0))
    assert ml._has_compiler() is True

    def boom(argv, **k):
        raise FileNotFoundError(argv[0])
    monkeypatch.setattr(subprocess, "run", boom)
    assert ml._has_compiler() is False
