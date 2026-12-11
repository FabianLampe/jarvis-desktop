from jarvis_core import config as core_config, doctor, hardware, location, setup_models
from jarvis_core.hardware import Hardware


def _run(monkeypatch, capsys, tmp_path, cached=None):
    cfg = tmp_path / "config.yaml"
    cfg.write_text("profile: home\n", encoding="utf-8")
    monkeypatch.setattr(core_config, "default_config_path", lambda: cfg)
    hw = Hardware(os="macos", arch="arm64", ram_gb=48.0)
    monkeypatch.setattr(hardware, "detect", lambda: hw)
    monkeypatch.setattr(doctor, "installed_models", lambda host: [])
    monkeypatch.setattr(location, "cached_place", lambda now=None: cached)
    monkeypatch.setattr(doctor.requests, "get", lambda *a, **k: (_ for _ in ()).throw(doctor.requests.RequestException()))
    doctor.main()
    return capsys.readouterr().out


def test_doctor_shows_hardware_tier_and_location(monkeypatch, capsys, tmp_path):
    out = _run(monkeypatch, capsys, tmp_path)
    assert "Hardware     " in out
    assert "Empfehlung   Stufe large" in out
    assert "Standort     " in out


def test_doctor_location_from_cache_never_locates(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(location, "current", lambda: (_ for _ in ()).throw(AssertionError("locate")))
    out = _run(monkeypatch, capsys, tmp_path, cached=(location.Place(1.0, 2.0, "Bremen", "system"), 300.0))
    assert "automatisch: Bremen (vor 5 min)" in out
    assert "1.0" not in out.split("Standort")[1].splitlines()[0]


def test_doctor_marks_fixed_profile(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(setup_models, "fixed_local_profile", lambda local: "small")
    out = _run(monkeypatch, capsys, tmp_path)
    assert "fest in config.local.yaml" in out


def _run_hw(monkeypatch, capsys, tmp_path, yaml, hw):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(yaml, encoding="utf-8")
    monkeypatch.setattr(core_config, "default_config_path", lambda: cfg)
    monkeypatch.setattr(hardware, "detect", lambda: hw)
    monkeypatch.setattr(doctor, "installed_models", lambda host: [])
    monkeypatch.setattr(location, "cached_place", lambda now=None: None)
    monkeypatch.setattr(doctor.requests, "get", lambda *a, **k: (_ for _ in ()).throw(doctor.requests.RequestException()))
    doctor.main()
    return capsys.readouterr().out


GTX = Hardware(os="windows", arch="AMD64", ram_gb=32.0, gpu_name="NVIDIA GeForce GTX 1660 Ti", vram_gb=6.0)


def test_doctor_warns_xtts_on_small_nvidia_card(monkeypatch, capsys, tmp_path):
    out = _run_hw(monkeypatch, capsys, tmp_path, "profile: small\nvoice:\n  tts_engine: xtts\n", GTX)
    assert "Klonstimme (XTTS)" in out and "`profile: home` in config.local.yaml" in out


def test_doctor_no_xtts_hint_for_home_edge_or_big_card(monkeypatch, capsys, tmp_path):
    for yaml, hw in (("profile: home\nvoice:\n  tts_engine: xtts\n", GTX),
                     ("profile: small\nvoice:\n  tts_engine: edge\n", GTX),
                     ("profile: small\nvoice:\n  tts_engine: auto\n",
                      Hardware(os="windows", arch="AMD64", ram_gb=32.0, gpu_name="RTX 4070", vram_gb=12.0)),
                     ("profile: small\nvoice:\n  tts_engine: xtts\n", Hardware(os="macos", arch="arm64", ram_gb=16.0))):
        assert "Klonstimme (XTTS)" not in _run_hw(monkeypatch, capsys, tmp_path, yaml, hw)
