"""Tests for the LM Studio model loader."""

import subprocess

import pytest
from text_to_sql_benchmark.config import LMStudioConfig
from text_to_sql_benchmark.model_loader import LMStudioLoader


def _cfg(**overrides) -> LMStudioConfig:
    base = dict(
        enabled=True,
        context_length=16384,
        unload_before_load=True,
        gpu=None,
        lms_path="/fake/lms",
        context_overrides={},
    )
    base.update(overrides)
    return LMStudioConfig(**base)


class _FakeRun:
    """Records subprocess.run calls and returns a canned result."""

    def __init__(self, returncode=0, stderr=""):
        self.calls: list[list[str]] = []
        self.returncode = returncode
        self.stderr = stderr

    def __call__(self, cmd, capture_output=True, text=True):
        self.calls.append(cmd)
        return subprocess.CompletedProcess(
            cmd, self.returncode, stdout="", stderr=self.stderr
        )


@pytest.fixture
def fake_run(monkeypatch):
    runner = _FakeRun()
    monkeypatch.setattr(subprocess, "run", runner)
    return runner


class TestEnsureLoaded:
    def test_uses_default_context_length(self, fake_run):
        LMStudioLoader(_cfg()).ensure_loaded("qwen/qwen3-14b")
        load_cmd = fake_run.calls[-1]
        assert load_cmd == [
            "/fake/lms",
            "load",
            "qwen/qwen3-14b",
            "-c",
            "16384",
            "-y",
        ]

    def test_uses_per_model_override(self, fake_run):
        cfg = _cfg(context_overrides={"google/gemma-4-e2b": 8192})
        LMStudioLoader(cfg).ensure_loaded("google/gemma-4-e2b")
        assert "-c" in fake_run.calls[-1]
        idx = fake_run.calls[-1].index("-c")
        assert fake_run.calls[-1][idx + 1] == "8192"

    def test_unloads_before_load(self, fake_run):
        LMStudioLoader(_cfg(unload_before_load=True)).ensure_loaded("m")
        assert fake_run.calls[0] == ["/fake/lms", "unload", "--all"]
        assert fake_run.calls[1][:2] == ["/fake/lms", "load"]

    def test_no_unload_when_disabled(self, fake_run):
        LMStudioLoader(_cfg(unload_before_load=False)).ensure_loaded("m")
        assert len(fake_run.calls) == 1
        assert fake_run.calls[0][:2] == ["/fake/lms", "load"]

    def test_gpu_flag_only_when_set(self, fake_run):
        LMStudioLoader(_cfg(gpu="max")).ensure_loaded("m")
        assert fake_run.calls[-1][-2:] == ["--gpu", "max"]

    def test_no_gpu_flag_by_default(self, fake_run):
        LMStudioLoader(_cfg(gpu=None)).ensure_loaded("m")
        assert "--gpu" not in fake_run.calls[-1]

    def test_disabled_is_noop(self, fake_run):
        LMStudioLoader(_cfg(enabled=False)).ensure_loaded("m")
        assert fake_run.calls == []

    def test_load_failure_raises(self, monkeypatch):
        runner = _FakeRun(returncode=1, stderr="boom")
        monkeypatch.setattr(subprocess, "run", runner)
        with pytest.raises(RuntimeError, match="boom"):
            LMStudioLoader(_cfg(unload_before_load=False)).ensure_loaded("m")


class TestUnloadAll:
    def test_unload_all(self, fake_run):
        LMStudioLoader(_cfg()).unload_all()
        assert fake_run.calls == [["/fake/lms", "unload", "--all"]]

    def test_disabled_is_noop(self, fake_run):
        LMStudioLoader(_cfg(enabled=False)).unload_all()
        assert fake_run.calls == []


class TestResolveBinary:
    def test_configured_path_wins(self, monkeypatch):
        monkeypatch.setattr(
            "text_to_sql_benchmark.model_loader.shutil.which",
            lambda _: "/from/path/lms",
        )
        assert LMStudioLoader(_cfg(lms_path="/explicit/lms")).lms == (
            "/explicit/lms"
        )

    def test_falls_back_to_path(self, monkeypatch):
        monkeypatch.setattr(
            "text_to_sql_benchmark.model_loader.shutil.which",
            lambda _: "/from/path/lms",
        )
        assert LMStudioLoader(_cfg(lms_path=None)).lms == "/from/path/lms"

    def test_raises_when_not_found(self, monkeypatch):
        monkeypatch.setattr(
            "text_to_sql_benchmark.model_loader.shutil.which",
            lambda _: None,
        )
        monkeypatch.setattr(
            "text_to_sql_benchmark.model_loader._DEFAULT_LMS",
            type("P", (), {"exists": lambda self: False})(),
        )
        with pytest.raises(FileNotFoundError, match="lms CLI not found"):
            LMStudioLoader(_cfg(lms_path=None))
