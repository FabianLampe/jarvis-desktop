"""Hardware-Erkennung und Empfehlung einer Modellstufe (lite/small/mid/large)."""
from __future__ import annotations

import platform
import subprocess
import sys
from dataclasses import dataclass

TIERS: tuple[str, ...] = ("lite", "small", "mid", "large")

_RAM_TOLERANZ_GB = 2.0    # gemeldeter RAM liegt knapp unter dem Nennwert (z. B. 15,6 statt 16)
_VRAM_TOLERANZ_GB = 0.5
_CREATE_NO_WINDOW = 0x08000000


@dataclass(frozen=True)
class Hardware:
    os: str                   # "macos" | "windows" | "other"
    arch: str
    ram_gb: float
    gpu_name: str | None = None
    vram_gb: float | None = None

    @property
    def accel(self) -> str:
        if self.os == "macos" and self.arch == "arm64":
            return "apple"
        if self.vram_gb:
            return "nvidia"
        return "cpu"


def parse_nvidia_smi(text: str) -> tuple[str, float] | None:
    """Name und VRAM (GB) der größten Karte aus `name,memory.total` (MiB); sonst None."""
    best: tuple[str, float] | None = None
    for line in (text or "").splitlines():
        name, sep, mem = line.rpartition(",")
        if not sep:
            continue
        try:
            gb = round(float(mem.strip()) / 1024, 1)
        except ValueError:
            continue
        name = name.strip()
        if name and (best is None or gb > best[1]):
            best = (name, gb)
    return best


def _nvidia_smi() -> tuple[str, float] | None:
    if sys.platform != "win32":
        return None
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3, creationflags=_CREATE_NO_WINDOW)
        return parse_nvidia_smi(out.stdout) if out.returncode == 0 else None
    except Exception:
        return None


def detect() -> Hardware:
    """Erkennt die Hardware; wirft nie (Fehler ⇒ keine GPU / RAM 0)."""
    os_name = {"darwin": "macos", "win32": "windows"}.get(sys.platform, "other")
    try:
        arch = platform.machine()
    except Exception:
        arch = ""
    try:
        import psutil
        ram = psutil.virtual_memory().total / 1024 ** 3
    except Exception:
        ram = 0.0
    gpu = _nvidia_smi() if os_name == "windows" else None
    return Hardware(os=os_name, arch=arch, ram_gb=ram,
                    gpu_name=gpu[0] if gpu else None, vram_gb=gpu[1] if gpu else None)


def _cpu_tier(ram: float) -> str:
    return "small" if ram + _RAM_TOLERANZ_GB >= 16 else "lite"


def recommend_tier(hw: Hardware) -> str:
    ram = hw.ram_gb
    if hw.accel == "apple":
        for tier, minimum in (("large", 40), ("mid", 24), ("small", 12)):
            if ram + _RAM_TOLERANZ_GB >= minimum:
                return tier
        return "lite"
    if hw.accel == "nvidia":
        vram = (hw.vram_gb or 0) + _VRAM_TOLERANZ_GB
        if vram >= 24 and ram + _RAM_TOLERANZ_GB >= 48:
            return "large"
        if vram >= 12:
            return "mid"
        if vram >= 6:
            return "small"
    return _cpu_tier(ram)


def describe(hw: Hardware) -> str:
    os_label = {"macos": "macOS", "windows": "Windows"}.get(hw.os, "Sonstiges System")
    if hw.accel == "apple":
        gpu = "Apple Silicon"
    elif hw.accel == "nvidia":
        gpu = f"{hw.gpu_name} ({hw.vram_gb:.0f} GB)"
    else:
        gpu = "keine Nvidia-Grafikkarte"
    return f"{os_label} · {gpu} · {hw.ram_gb:.0f} GB RAM"
