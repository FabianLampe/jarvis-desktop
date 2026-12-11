"""Modell-Einrichtung (python -m jarvis_core.setup_models): fragt vor jedem Download."""
import json
from pathlib import Path

import pytest

from jarvis_core import config, setup_models
from jarvis_core.setup_models import choose_tier, fixed_local_profile, tier_rows, write_local_profile

ROOT = Path(__file__).parent.parent


def _cfg(profile="mac"):
    return config.load(ROOT / "config.yaml", profile)


def test_profile_models_lists_each_model_once():
    models = setup_models.profile_models(_cfg("mac"))
    assert models == sorted(set(models)) and "gemma4:26b" in models
    assert setup_models.profile_models(_cfg("mac-small")) == ["qwen2.5:7b"]


def test_missing_models_matches_tags():
    cfg = _cfg("mac-small")
    assert setup_models.missing_models(cfg, ["qwen2.5:7b"]) == []
    assert setup_models.missing_models(cfg, ["qwen2.5:14b"]) == ["qwen2.5:7b"]
    assert setup_models.is_installed("nomic-embed-text", ["nomic-embed-text:latest"])


class _Resp:
    ok, status_code, text = True, 200, ""

    def __init__(self, lines=(), tags=()):
        self._lines, self._tags = lines, tags

    def json(self):
        return {"models": [{"name": n} for n in self._tags]}

    def iter_lines(self):
        return iter(json.dumps(m).encode() for m in self._lines)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_pull_reports_success_and_error(monkeypatch):
    monkeypatch.setattr(setup_models.requests, "post", lambda *a, **k: _Resp(
        [{"status": "pulling", "total": 10, "completed": 5}, {"status": "success"}]))
    assert setup_models.pull("http://x", "m") is True
    monkeypatch.setattr(setup_models.requests, "post", lambda *a, **k: _Resp([{"error": "not found"}]))
    assert setup_models.pull("http://x", "m") is False


def test_main_never_downloads_without_consent(monkeypatch, capsys):
    monkeypatch.setattr(setup_models.requests, "get", lambda *a, **k: _Resp(tags=[]))
    monkeypatch.setattr(setup_models, "pull", lambda *a: pytest.fail("ohne Zustimmung geladen"))
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *_: "n")
    assert setup_models.main(["--profile", "mac-small"]) == 1
    assert "ollama pull qwen2.5:7b" in capsys.readouterr().out


def test_main_with_yes_pulls_missing(monkeypatch):
    pulled = []
    monkeypatch.setattr(setup_models.requests, "get", lambda *a, **k: _Resp(tags=[]))
    monkeypatch.setattr(setup_models, "pull", lambda host, m: pulled.append(m) or True)
    assert setup_models.main(["--profile", "mac-small", "--yes"]) == 0
    assert pulled == ["qwen2.5:7b"]


def test_write_local_profile_keeps_comments(tmp_path):
    f = tmp_path / "config.local.yaml"
    f.write_text("# Kopf\n# profile: mac-small   # Beispiel\nvoice:\n  stt_threads: 4\n", encoding="utf-8")
    write_local_profile(f, "mid")
    assert f.read_text(encoding="utf-8") == "# Kopf\n# profile: mac-small   # Beispiel\nvoice:\n  stt_threads: 4\nprofile: mid\n"
    write_local_profile(f, "small")
    assert f.read_text(encoding="utf-8").count("profile: small") == 1 and "profile: mid" not in f.read_text(encoding="utf-8")
    write_local_profile(f, None)
    assert fixed_local_profile(f) is None and "# profile: mac-small" in f.read_text(encoding="utf-8")


def test_write_local_profile_creates_file_and_ignores_auto(tmp_path):
    f = tmp_path / "config.local.yaml"
    write_local_profile(f, "mid")
    assert fixed_local_profile(f) == "mid"
    f.write_text("profile: auto   # egal\n", encoding="utf-8")
    assert fixed_local_profile(f) is None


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
