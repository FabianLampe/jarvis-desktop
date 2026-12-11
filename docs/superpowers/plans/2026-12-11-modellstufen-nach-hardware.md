# Modellstufen nach Hardware + Standort-Ortung — Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Jarvis wählt auf jedem Mac und Windows-PC passende Modelle (mit Auswahl beim Einrichten), das Wetter gilt für den aktuellen Standort aus den Ortungsdiensten, und Doku/Config enthalten keine Gerätedaten des Entwicklers mehr.

**Architecture:** Neues Modul `jarvis_core/hardware.py` erkennt Plattform, RAM und Nvidia-VRAM und empfiehlt eine plattformneutrale Stufe (`lite`/`small`/`mid`/`large`); `config.load` nutzt das für `profile: auto` und löst alte Profilnamen als Aliasse auf. `jarvis_core/setup_models.py` zeigt Hardware + Stufen und schreibt eine abweichende Wahl in `config.local.yaml`. Neues Modul `jarvis_core/location.py` liefert den Ort (fest → Ortungsdienst mit Cache → keiner) über `PlatformAdapter.locate()`; auf macOS über eine Hilfs-App mit vorkompiliertem Starter, auf Windows über WinRT.

**Tech Stack:** Python 3.11–3.13, psutil, `nvidia-smi`, pyobjc CoreLocation (macOS), `winrt-Windows.Devices.Geolocation` (Windows), C-Starter (clang/lipo, vorkompiliert im Repo), pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-modellstufen-nach-hardware-design.md`

## Global Constraints

- Nur macOS und Windows; Linux bleibt Plattform `other` ohne neue Funktionen.
- Stufen und Modelle exakt: `lite` = `qwen2.5:3b` (num_ctx 4096) · `small` = `qwen2.5:7b` (8192) · `mid` = `qwen2.5:14b` (8192) · `large` = bisheriges `mac`-Profil unverändert (gemma4:26b general/coder/agent, quick qwen2.5:7b, heavy+reasoning qwen4:35b-a3b, num_ctx 24576). `home` und `dev` bleiben unverändert.
- Aliasse: `mac` → `large`, `mac-mid` → `mid`, `mac-small` → `small`.
- Schwellen (2 GB RAM-Toleranz, 0,5 GB VRAM-Toleranz): Apple Silicon RAM ≥ 40 large, ≥ 24 mid, ≥ 12 small, sonst lite · Nvidia VRAM ≥ 24 **und** RAM ≥ 48 large, VRAM ≥ 12 mid, VRAM ≥ 6 small, sonst CPU-Regel · CPU (Windows ohne Nvidia, Intel-Mac): RAM ≥ 16 small, sonst lite.
- Nie ohne Rückfrage herunterladen; `--yes` zählt als Zustimmung.
- Standort: fester Ort aus Config hat Vorrang; `briefing.weather.auto: false` schaltet Ortung ab; **keine** IP-Ortung; Cache höchstens 30 min; Koordinaten nie im Log (nur Ortsname).
- macOS-Hilfs-App: Bundle-ID `local.jarvis.standort`, Name „Jarvis Standort“, `LSUIElement`, Ortungstexte, ad-hoc signiert; liegt im Jarvis-Datenordner.
- AppleScript nicht verwenden (Test zeigte: keine Ortungsfreigabe über `osacompile`).
- Texte deutsch, Anrede „Sir“. Tests: `caffeinate -i .venv/bin/python -m pytest -q -p no:cacheprovider`.
- Commits nur auf Fabians Auftrag (Arbeitsbaum enthält noch frühere, nicht committete Änderungen).

## Review Focus

1. Ortung verweigert/aus oder Hilfs-App hängt → Briefing und Wetter-Werkzeug antworten trotzdem zügig mit Hinweis statt zu hängen (Task 5, Test `test_resolve_none_when_locate_fails`; Task 7, Test `test_briefing_without_place_says_how_to_fix`).
2. Mehrere Nvidia-Karten oder kaputte `nvidia-smi`-Ausgabe → größte Karte zählt bzw. Rückfall auf CPU-Regel (Task 1, `test_parse_nvidia_smi_multi_and_garbage`).
3. Bestehende `config.local.yaml` mit `profile: mac-small` → läuft als `small` weiter (Task 2, `test_old_profile_names_are_aliases`).
4. `config.local.yaml` mit auskommentierter `# profile:`-Zeile und Kommentaren → Schreiben der Wahl ändert nur die eine aktive Zeile (Task 3, `test_write_local_profile_keeps_comments`).
5. Projektordner verschoben / `.venv` neu angelegt → Hilfs-App wird mit neuem Python-Pfad neu gebaut (Task 4, `test_ensure_app_rebuilds_on_new_python`).

---

### Task 1: Hardware-Erkennung und Stufenempfehlung

**Files:**
- Create: `jarvis_core/hardware.py`
- Test: `tests/test_hardware.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Hardware: os: str  # "macos"|"windows"|"other"; arch: str; ram_gb: float; gpu_name: str | None; vram_gb: float | None` mit Property `accel -> str` (`"apple"` wenn macos+arm64, `"nvidia"` wenn vram_gb, sonst `"cpu"`).
  - `TIERS: tuple[str, ...] = ("lite", "small", "mid", "large")`
  - `parse_nvidia_smi(text: str) -> tuple[str, float] | None` — Eingabe aus `nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits` (MiB); liefert Name und GB der größten Karte.
  - `detect() -> Hardware` — `sys.platform`, `platform.machine()`, psutil-RAM; `nvidia-smi` nur unter Windows, Timeout 3 s, Fehler ⇒ keine GPU.
  - `recommend_tier(hw: Hardware) -> str` — Schwellen aus Global Constraints.
  - `describe(hw: Hardware) -> str` — z. B. `"Windows · NVIDIA GeForce RTX 3060 (12 GB) · 32 GB RAM"`, `"macOS · Apple Silicon · 48 GB RAM"`, `"Windows · keine Nvidia-Grafikkarte · 16 GB RAM"`.

- [ ] **Step 1: Failing tests schreiben**

```python
from jarvis_core.hardware import Hardware, parse_nvidia_smi, recommend_tier, describe

def hw(os="macos", arch="arm64", ram=48.0, gpu=None, vram=None):
    return Hardware(os=os, arch=arch, ram_gb=ram, gpu_name=gpu, vram_gb=vram)

def test_apple_silicon_by_ram():
    assert [recommend_tier(hw(ram=r)) for r in (47.9, 32, 16, 8)] == ["large", "mid", "small", "lite"]

def test_nvidia_by_vram():
    w = dict(os="windows", arch="AMD64")
    assert recommend_tier(hw(**w, ram=64, gpu="RTX 4090", vram=24)) == "large"
    assert recommend_tier(hw(**w, ram=32, gpu="RTX 4090", vram=24)) == "mid"    # zu wenig RAM für large
    assert recommend_tier(hw(**w, ram=32, gpu="RTX 3060", vram=12)) == "mid"
    assert recommend_tier(hw(**w, ram=16, gpu="GTX 1660 Ti", vram=6)) == "small"
    assert recommend_tier(hw(**w, ram=16, gpu="GT 1030", vram=2)) == "small"    # CPU-Regel

def test_cpu_only_caps_at_small():
    assert recommend_tier(hw(os="windows", arch="AMD64", ram=64)) == "small"
    assert recommend_tier(hw(os="macos", arch="x86_64", ram=64)) == "small"     # Intel-Mac
    assert recommend_tier(hw(os="windows", arch="AMD64", ram=8)) == "lite"

def test_parse_nvidia_smi_multi_and_garbage():
    assert parse_nvidia_smi("NVIDIA GeForce GTX 1660 Ti, 6144\nNVIDIA RTX A6000, 49140\n") == ("NVIDIA RTX A6000", 48.0)
    assert parse_nvidia_smi("") is None and parse_nvidia_smi("No devices were found") is None

def test_describe():
    assert describe(hw(os="windows", arch="AMD64", ram=32, gpu="NVIDIA GeForce RTX 3060", vram=12)) == \
        "Windows · NVIDIA GeForce RTX 3060 (12 GB) · 32 GB RAM"
    assert describe(hw(ram=48)) == "macOS · Apple Silicon · 48 GB RAM"
```

- [ ] **Step 2:** `caffeinate -i .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_hardware.py` → FAIL (ModuleNotFoundError).
- [ ] **Step 3:** `jarvis_core/hardware.py` mit obigen Signaturen umsetzen.
- [ ] **Step 4:** Test erneut → PASS.

---

### Task 2: Profile = Stufen, Aliasse, `profile: auto` über Hardware

**Files:**
- Modify: `jarvis_core/config.py` (`_FALLBACK_PROFILES`, `_MAC_PROFILE_RAM` entfernen, `default_profile_name`, `load`)
- Modify: `config.yaml` (Profile `mac`→`large`, `mac-mid`→`mid`, `mac-small`→`small`; Kopfkommentar neutral, ohne „M5 Pro“/„GTX 1660 Ti“; `home`-Kommentar: „Windows mit 6-GB-Nvidia und Klonstimme (XTTS) auf der GPU“)
- Test: `tests/test_config_integrations.py` (`test_auto_profile`, `test_every_auto_profile_exists_in_config`, `test_config_yaml_has_all_profiles_and_no_duplicates` anpassen)

**Interfaces:**
- Consumes: `hardware.detect()`, `hardware.recommend_tier()`, `hardware.TIERS`.
- Produces:
  - `PROFILE_ALIASES: dict[str, str] = {"mac": "large", "mac-mid": "mid", "mac-small": "small"}`
  - `default_profile_name(hw: Hardware | None = None) -> str` (None ⇒ `detect()`).
  - `load(...)`: Name nach Alias-Auflösung; `Profile.name` ist der aufgelöste Name. Fehlt `gpu_monitor` im Profil, gilt `shutil.which("nvidia-smi") is not None`.
  - `total_ram_gb()` bleibt.

- [ ] **Step 1: Failing tests**

```python
def test_auto_profile_uses_hardware():
    from jarvis_core.hardware import Hardware
    assert config.default_profile_name(Hardware("windows", "AMD64", 32, "RTX 3060", 12)) == "mid"
    assert config.default_profile_name(Hardware("macos", "arm64", 47.9, None, None)) == "large"

def test_old_profile_names_are_aliases(tmp_path):
    base = tmp_path / "config.yaml"; base.write_text((ROOT / "config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "config.local.yaml").write_text("profile: mac-small\n")
    assert config.load(base).profile.name == "small"
    assert config.load(ROOT / "config.yaml", "mac").profile.general == "gemma4:26b"

def test_every_tier_exists_in_config():
    from jarvis_core.hardware import TIERS
    for name in TIERS:
        assert config.load(ROOT / "config.yaml", name).profile.general
```

  `test_config_yaml_has_all_profiles_and_no_duplicates`: `{"dev", "home", "lite", "small", "mid", "large"} <= set(raw["profiles"])`, `config.load(cfg_path, "large").profile.gpu_monitor is False`.

- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Umsetzen. `default_profile_name` ruft nur `recommend_tier`; alte RAM-Tabelle entfällt (Doctor nutzt sie in Task 8 nicht mehr).
- [ ] **Step 4:** `caffeinate -i .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_config_integrations.py tests/test_setup_models.py` → PASS (setup_models-Tests ggf. an neue Namen anpassen).

---

### Task 3: Stufenwahl beim Einrichten

**Files:**
- Modify: `jarvis_core/setup_models.py`
- Test: `tests/test_setup_models.py`

**Interfaces:**
- Consumes: `hardware.detect/recommend_tier/describe/TIERS`, `config.load`, `config.local_config_path`.
- Produces:
  - `tier_rows(cfg_path: Path) -> list[tuple[str, list[str], float | None]]` — je Stufe (Name, Modelle, GB-Summe aus `APPROX_GB` oder None).
  - `fixed_local_profile(local: Path) -> str | None` — aktive (nicht auskommentierte) Top-Level-Zeile `profile:` außer `auto`.
  - `write_local_profile(local: Path, name: str | None) -> None` — ersetzt die aktive `profile:`-Zeile, fügt sonst eine am Ende an; `None` entfernt die aktive Zeile. Kommentare und übrige Zeilen bleiben byte-gleich. Datei fehlt ⇒ wird angelegt.
  - `choose_tier(recommended: str, rows, ask: Callable[[str], str]) -> str` — Enter ⇒ Empfehlung; Nummer 1–4 ⇒ Stufe; größer als Empfehlung ⇒ zweite Frage `"… ist für dieses Gerät zu groß. Trotzdem? [j/N] "`, Nein ⇒ Empfehlung; ungültig ⇒ erneut fragen (höchstens 3×, dann Empfehlung).
  - `main()`: neue Option `--choose`; Ablauf: Hardware-Zeile drucken → ist `fixed_local_profile` gesetzt und kein `--choose`, dieses verwenden → sonst (tty, ohne `--yes`) Tabelle wie im Spec drucken (`▸` vor der Empfehlung, „(empfohlen)“, „(zu groß für dieses Gerät)“) und `choose_tier`; Wahl ≠ Empfehlung ⇒ `write_local_profile(local, wahl)`, Wahl = Empfehlung ⇒ `write_local_profile(local, None)` nur wenn vorher eine feste Zeile da war und `--choose` gesetzt ist → dann wie bisher fehlende Modelle laden (Profil = Wahl).

- [ ] **Step 1: Failing tests**

```python
def test_write_local_profile_keeps_comments(tmp_path):
    f = tmp_path / "config.local.yaml"
    f.write_text("# Kopf\n# profile: mac-small   # Beispiel\nvoice:\n  stt_threads: 4\n", encoding="utf-8")
    write_local_profile(f, "mid")
    assert f.read_text(encoding="utf-8") == "# Kopf\n# profile: mac-small   # Beispiel\nvoice:\n  stt_threads: 4\nprofile: mid\n"
    write_local_profile(f, "small")
    assert f.read_text(encoding="utf-8").count("profile: small") == 1 and "profile: mid" not in f.read_text(encoding="utf-8")
    write_local_profile(f, None)
    assert fixed_local_profile(f) is None and "# profile: mac-small" in f.read_text(encoding="utf-8")

def test_choose_tier():
    rows = [("lite", [], 1.9), ("small", [], 4.7), ("mid", [], 9.0), ("large", [], 56.0)]
    assert choose_tier("mid", rows, iter([""]).__next__) == "mid"
    assert choose_tier("mid", rows, iter(["2"]).__next__) == "small"
    assert choose_tier("mid", rows, iter(["4", "n"]).__next__) == "mid"
    assert choose_tier("mid", rows, iter(["4", "j"]).__next__) == "large"
    assert choose_tier("mid", rows, iter(["x", "9", "1"]).__next__) == "lite"

def test_tier_rows_sum_known_sizes():
    rows = dict((n, gb) for n, _, gb in tier_rows(ROOT / "config.yaml"))
    assert rows["lite"] == 1.9 and rows["small"] == 4.7 and rows["mid"] == 9.0
```

- [ ] **Step 2:** → FAIL. **Step 3:** umsetzen. **Step 4:** → PASS.
- [ ] **Step 5 (manuell):** `.venv/bin/python -m jarvis_core.setup_models --choose` auf dem Mac: zeigt „macOS · Apple Silicon · 48 GB RAM“, Empfehlung `large`; Enter ⇒ „Alle Modelle sind vorhanden.“; `config.local.yaml` danach ohne neue `profile:`-Zeile.

---

### Task 4: macOS-Hilfs-App „Jarvis Standort“

**Files:**
- Create: `jarvis_core/platform/mac_location/__init__.py` (`ensure_app`, `run_app`)
- Create: `jarvis_core/platform/mac_location/launcher.c`
- Create: `jarvis_core/platform/mac_location/launcher` (vorkompiliert, universal; Build-Befehl als Kommentar im C-Quelltext und in `docs/werkzeug-erweiterungen.md`)
- Create: `jarvis_core/platform/mac_location/locate.py` (läuft *in* der Hilfs-App)
- Modify: `jarvis_core/platform/mac.py` (`locate`)
- Modify: `requirements.txt` (`pyobjc-framework-CoreLocation>=10; sys_platform == "darwin"`)
- Test: `tests/test_mac_location.py` (Modul-Skip, wenn nicht darwin)

**Interfaces:**
- Produces:
  - `launcher.c`: ermittelt eigenen Pfad (`_NSGetExecutablePath`), liest `../Resources/python` und `../Resources/script` (je eine Zeile), `execv(python, [python, "-u", script, argv[1:]...])`. Build: `clang -O2 -arch arm64 -arch x86_64 -o launcher launcher.c`.
  - `locate.py <out.json>`: CoreLocation wie im Test-Skript (`requestWhenInUseAuthorization`, Genauigkeit 100 m, höchstens 20 s, Reverse-Geocoding höchstens 8 s); schreibt `{"ok": true, "lat", "lon", "accuracy_m", "name"}` oder `{"ok": false, "error": "denied"|"off"|"timeout"}`.
  - `ensure_app(data_dir: Path, python: Path = Path(sys.executable)) -> Path` — legt `data_dir/"Jarvis Standort.app"` an (Info.plist per `plistlib` mit Werten aus Global Constraints, `CFBundleExecutable` `jarvis-standort`, Starter kopieren; mit `clang` neu bauen, sonst die vorkompilierte Datei), schreibt `Resources/python` und `Resources/script`, `xattr -dr com.apple.quarantine`, `codesign -s - --force`. Baut nur neu, wenn `Resources/python` vom übergebenen Pfad abweicht oder etwas fehlt.
  - `run_app(app: Path, timeout_s: float = 30) -> dict | None` — `open -W -g -n <app> --args <tmp.json>` mit Timeout; liest JSON; Fehler/Timeout ⇒ None.
  - `MacAdapter.locate(timeout_s: float = 30) -> dict | None` — `run_app(ensure_app(self.data_dir()))`, liefert nur bei `ok` `{"lat", "lon", "accuracy_m", "name"}`.

- [ ] **Step 1: Failing tests**

```python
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
```

- [ ] **Step 2:** → FAIL. **Step 3:** umsetzen, Starter universal bauen (`lipo -info launcher` zeigt `x86_64 arm64`). **Step 4:** → PASS.
- [ ] **Step 5 (manuell, Fabians Mac):** `.venv/bin/python -c "from jarvis_core.platform import current; print(current().locate())"` → macOS fragt einmal für „Jarvis Standort“, danach Ort mit Name (Test vom 11.12.: Bremen).

---

### Task 5: Standort-Auflösung mit Cache

**Files:**
- Create: `jarvis_core/location.py`
- Modify: `jarvis_core/platform/base.py` (`locate(self, timeout_s: float = 30) -> Optional[dict]` ⇒ None)
- Modify: `jarvis_core/config.py` (`BriefingConfig`, `DEFAULT_BRIEFING`)
- Test: `tests/test_location.py`, `tests/test_briefing_config.py` anpassen

**Interfaces:**
- Consumes: `current().locate()`, `current().data_dir()`.
- Produces:
  - `BriefingConfig`: `github_repo: Optional[str] = None`, `weather_auto: bool = True`, `weather_lat/weather_lon: Optional[float] = None`, `weather_ort: Optional[str] = None`. YAML: `briefing.weather: {auto, lat, lon, ort}`; `DEFAULT_BRIEFING["github_repo"] = None`, `"weather": {"auto": True}`.
  - `@dataclass(frozen=True) class Place: lat: float; lon: float; name: str | None; source: str  # "config"|"system"`
  - `resolve(cfg, *, now: Callable[[], float] = time.time, max_age_s: float = 1800) -> Place | None` — fester Ort (lat+lon gesetzt) ⇒ `source="config"`, Name = `weather_ort`; `weather_auto` False ⇒ None; Cache `data_dir()/standort.json` (`{lat, lon, name, ts}`) jünger als `max_age_s` ⇒ daraus; sonst `locate()`; Erfolg ⇒ Cache schreiben; Misserfolg ⇒ Cache jünger als 24 h oder None. Log nur `"Standort: %s"` mit Name.
  - `UNKNOWN_HINT = "Ihren Standort kenne ich nicht, Sir. Bitte Ortungsdienste für „Jarvis Standort“ erlauben oder in config.local.yaml unter briefing.weather einen Ort eintragen."`
  - `place_label(place: Place) -> str` — Name oder `"Ihrem Standort"`.

- [ ] **Step 1: Failing tests** (Adapter per `monkeypatch.setattr(location, "current", lambda: Fake(tmp_path, result))`)

```python
def test_fixed_place_wins(tmp_path): ...  # cfg mit weather lat/lon/ort ⇒ Place(52.5, 13.4, "Berlin", "config"), locate nie aufgerufen
def test_auto_off_returns_none(tmp_path): ...  # weather.auto false ⇒ None, locate nie aufgerufen
def test_resolve_caches_for_30_min(tmp_path): ...  # 1. Aufruf ruft locate, 2. (now+600) nicht, 3. (now+1900) wieder
def test_resolve_none_when_locate_fails(tmp_path): ...  # locate ⇒ None, kein Cache ⇒ None; Cache 2 h alt ⇒ Place aus Cache
def test_briefing_defaults_have_no_personal_values():
    cfg = config.load(None)
    assert cfg.briefing.github_repo is None and cfg.briefing.weather_auto and cfg.briefing.weather_ort is None
```

- [ ] **Step 2:** → FAIL. **Step 3:** umsetzen; `test_briefing_config.py` auf neue Defaults umstellen (fester Berlin-Ort bleibt als Test für Override). **Step 4:** → PASS.

---

### Task 6: Windows-Ortung

**Files:**
- Modify: `jarvis_core/platform/windows.py` (`locate`)
- Modify: `requirements.txt` (`winrt-runtime>=2; sys_platform == "win32"`, `winrt-Windows.Devices.Geolocation>=2; sys_platform == "win32"`)
- Test: `tests/test_platform_windows_location.py`

**Interfaces:**
- Produces: `WindowsAdapter.locate(timeout_s: float = 30) -> dict | None` — `Geolocator()` mit `DesiredAccuracyInMeters = 100`, `get_geoposition_async()` per `asyncio.run(asyncio.wait_for(..., timeout_s))`; liefert `{"lat", "lon", "accuracy_m", "name": None}`; ImportError, Zugriff verweigert, Timeout ⇒ None (Grund im Debug-Log).

- [ ] **Step 1: Failing test** — ohne installiertes winrt (auf dem Mac immer) liefert `WindowsAdapter().locate(1)` None; mit `sys.modules`-Attrappe für `winrt.windows.devices.geolocation`, deren `get_geoposition_async` ein Objekt mit `coordinate.point.position.latitude/longitude` und `coordinate.accuracy` liefert ⇒ Dict mit diesen Werten.
- [ ] **Step 2:** → FAIL. **Step 3:** umsetzen. **Step 4:** → PASS.

---

### Task 7: Wetter-Werkzeug und Briefing nutzen den Standort

**Files:**
- Modify: `jarvis_core/tools/weather_tools.py` (`weather`)
- Modify: `jarvis_core/briefing/aggregator.py` (`collect`, `build_script`)
- Test: `tests/test_weather_tools.py` (bzw. bestehende Wetter-Tests), `tests/test_briefing*.py`

**Interfaces:**
- Consumes: `location.resolve`, `location.place_label`, `location.UNKNOWN_HINT`.
- Produces: `collect()` liefert zusätzlich `"place_known": bool`; Issues nur, wenn `github_repo` gesetzt; Wetter mit `"ort": place_label(place)`. `build_script`: ohne Ort ⇒ `UNKNOWN_HINT` statt „Das Wetter erreiche ich gerade nicht“; Wetterdienst-Fehler bei bekanntem Ort ⇒ bisheriger Satz. `weather()`: ohne `place` und ohne Ort ⇒ `ToolError(UNKNOWN_HINT)`.

- [ ] **Step 1: Failing tests**

```python
def test_briefing_without_place_says_how_to_fix():
    lines = build_script({"datetime": "Freitag, 11. Dezember, 10:00 Uhr", "weather": None, "place_known": False,
                          "issues": None, "mails": None, "events": None, "calendar": False, "system": {}, "repo": None})
    assert UNKNOWN_HINT in lines
def test_weather_tool_uses_resolved_place(monkeypatch): ...  # resolve ⇒ Place(53.08, 8.8, "Bremen", "system"); Antwort beginnt mit "Bremen, heute:"
def test_weather_tool_without_place_raises_hint(monkeypatch): ...  # resolve ⇒ None ⇒ ToolError mit UNKNOWN_HINT
def test_collect_skips_issues_without_repo(monkeypatch): ...  # github.open_issues nie aufgerufen
```

- [ ] **Step 2:** → FAIL. **Step 3:** umsetzen (Ortsauflösung im Briefing im selben Thread-Pool, Timeout wie andere Quellen). **Step 4:** → PASS.

---

### Task 8: Prüfung, Einrichtungsskripte, Doku, eigene Werte

**Files:**
- Modify: `jarvis_core/doctor.py` (`suggest_profile` entfernen; Zeilen `Hardware`, `Empfehlung`, `Profil`, `Standort`)
- Modify: `jarvis_core/location.py` (`main()`: `python -m jarvis_core.location --setup` ⇒ auf macOS `ensure_app` + einmal `locate`, druckt Ortsname oder Hinweis; Windows/sonst nur `locate`)
- Modify: `start_jarvis_mac.sh` (`--setup`: nach Modellen `"$PY" -m jarvis_core.location --setup || true`), `scripts/setup_windows.ps1` (gleicher Aufruf nach den Modellen)
- Modify: `README.md`, `docs/EINRICHTUNG.md`, `config.local.example.yaml`, `config.yaml` (Briefing ohne Repo/Hamburg, `weather: {auto: true}`)
- Modify (lokal, nicht eingecheckt): `config.local.yaml` — `briefing: {github_repo: "FabianLampe/jarvis-desktop"}`
- Modify: `docs/OFFENE-PUNKTE.md`
- Test: `tests/test_doctor.py` (falls vorhanden; sonst Rauchtest, dass `doctor.main()` mit Fake-Ollama durchläuft)

**Interfaces:**
- Consumes: alles Vorherige.
- Doctor-Ausgabe: `Hardware     <describe(hw)>`, `Empfehlung   Stufe <tier>`, `Profil: <name>` (+ „fest in config.local.yaml“), `Standort     fest: Berlin | automatisch: Bremen (vor 5 min) | automatisch: noch unbekannt | aus`.

- [ ] **Step 1:** Doctor-Test schreiben (Ausgabe enthält „Hardware“, „Empfehlung   Stufe“, „Standort“) → FAIL → umsetzen → PASS.
- [ ] **Step 2:** README „Requirements“ + Stufentabelle neutral (keine 48 GB/M5 Pro/1660 Ti; `home` als „Windows, 6-GB-Nvidia, Klonstimme auf der GPU“), Abschnitt „Weather location“ (Ortungsdienste, fester Ort, `auto: false`), Setup-Abschnitt nennt Stufenwahl und `--models --choose`. `docs/EINRICHTUNG.md`: gleiche Tabelle, Ortungsfreigabe erklärt (macOS: Systemeinstellungen → Datenschutz → Ortungsdienste → „Jarvis Standort“; Windows: Einstellungen → Datenschutz → Position → „Desktop-Apps den Zugriff erlauben“), „Wetter Hamburg“-Satz ersetzen. `config.local.example.yaml`: `# profile: small   # lite | small | mid | large | home | dev`.
- [ ] **Step 3:** `grep -n -i "1660\|M5 Pro\|48 GB\|Hamburg\|FabianLampe/jarvis-desktop\"" README.md config.yaml docs/EINRICHTUNG.md config.local.example.yaml jarvis_core/config.py` → nur die Klon-URL in README/EINRICHTUNG bleibt.
- [ ] **Step 4:** Volle Suite: `caffeinate -i .venv/bin/python -m pytest -q -p no:cacheprovider` → alle grün.
- [ ] **Step 5 (manuell, Mac):** `./start_jarvis_mac.sh --check` zeigt Hardware, Empfehlung `large`, Profil `large`, Standort Bremen. Briefing in der App nennt Bremen.
- [ ] **Step 6:** `docs/OFFENE-PUNKTE.md`: Erledigt (2026-12-11) eintragen; „Noch nicht live getestet“: Stufenerkennung + Ortung auf echtem Windows (mit/ohne Nvidia), Stufenwahl auf einem kleineren Mac; Linux unter „Bewusst nicht“ / später.
- [ ] **Step 7:** Fabian fragen, ob committet werden soll.
