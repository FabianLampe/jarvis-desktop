"""Hilfs-App "Jarvis Standort": macOS vergibt die Ortungsfreigabe nur an App-Bundles.

Die App besteht aus einem kleinen kompilierten Starter, der den Python-Interpreter mit
locate.py startet (CoreLocation). Sie liegt im Jarvis-Datenordner und ist ad-hoc signiert.
"""

from __future__ import annotations

import json
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from ..base import PlatformError

APP_NAME = "Jarvis Standort"
BUNDLE_ID = "local.jarvis.standort"
EXECUTABLE = "jarvis-standort"
_HERE = Path(__file__).resolve().parent
_USAGE = "Jarvis nutzt den Standort für das Wetter."


def _info_plist() -> bytes:
    return plistlib.dumps({
        "CFBundleExecutable": EXECUTABLE,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": APP_NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "1.0",
        "CFBundleVersion": "1",
        "LSMinimumSystemVersion": "13.0",
        "LSUIElement": True,
        "NSLocationUsageDescription": _USAGE,
        "NSLocationWhenInUseUsageDescription": _USAGE,
    })


def _has_compiler() -> bool:
    """Command Line Tools installiert? Ohne sie ist /usr/bin/clang nur ein Platzhalter, der den
    Installationsdialog „Entwicklerwerkzeuge“ öffnet — dann den mitgelieferten Starter nehmen."""
    try:
        return subprocess.run(["xcode-select", "-p"], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _build_launcher(target: Path) -> None:
    clang = shutil.which("clang") if _has_compiler() else None
    if clang:
        r = subprocess.run([clang, "-O2", "-arch", "arm64", "-arch", "x86_64", "-o", str(target),
                            str(_HERE / "launcher.c")], capture_output=True, timeout=120)
        if r.returncode != 0:  # etwa nur eine Architektur installiert
            r = subprocess.run([clang, "-O2", "-o", str(target), str(_HERE / "launcher.c")],
                               capture_output=True, timeout=120)
        if r.returncode == 0:
            return
    shutil.copy2(_HERE / "launcher", target)


def ensure_app(data_dir: Path, python: Path = Path(sys.executable)) -> Path:
    app = Path(data_dir) / f"{APP_NAME}.app"
    res = app / "Contents" / "Resources"
    exe = app / "Contents" / "MacOS" / EXECUTABLE
    py_file = res / "python"
    script = _HERE / "locate.py"
    if (exe.exists() and (app / "Contents/Info.plist").exists() and py_file.exists()
            and py_file.read_text().strip() == str(python)
            and (res / "script").exists() and (res / "script").read_text().strip() == str(script)):
        return app
    if app.exists():
        shutil.rmtree(app)
    (app / "Contents" / "MacOS").mkdir(parents=True)
    res.mkdir(parents=True)
    (app / "Contents/Info.plist").write_bytes(_info_plist())
    _build_launcher(exe)
    exe.chmod(0o755)
    py_file.write_text(str(python) + "\n")
    (res / "script").write_text(str(script) + "\n")
    try:
        subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(app)],
                       capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        r = subprocess.run(["codesign", "-s", "-", "--force", str(app)],
                           capture_output=True, text=True, timeout=60)
        err = "" if r.returncode == 0 else r.stderr.strip()[:200]
    except (OSError, subprocess.SubprocessError) as exc:
        err = str(exc)
    if err or r.returncode != 0:
        shutil.rmtree(app, ignore_errors=True)  # kein unsigniertes Bundle zurücklassen
        raise PlatformError(f"Signieren der Standort-App fehlgeschlagen: {err}")
    return app


def run_app(app: Path, timeout_s: float = 30) -> Optional[dict]:
    with tempfile.TemporaryDirectory(prefix="jarvis-standort-") as tmp:
        out = Path(tmp) / "standort.json"
        try:
            r = subprocess.run(["open", "-W", "-g", "-n", str(app), "--args", str(out)],
                               capture_output=True, text=True, timeout=timeout_s)
        except (OSError, subprocess.SubprocessError):
            return None
        if r.returncode != 0:
            return None
        try:
            data = json.loads(out.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None
