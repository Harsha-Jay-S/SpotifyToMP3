from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core import (
    _spotdl_bin,
    spotdl_mode,
)


class TestSpotdlBin:
    def test_finds_spotdl_on_path(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("shutil.which", lambda cmd: "/usr/local/bin/spotdl" if cmd == "spotdl" else None)
        assert _spotdl_bin() == "/usr/local/bin/spotdl"

    def test_finds_spotdl_in_venv(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("shutil.which", lambda cmd: None)
        monkeypatch.setenv("SPOTIFYTOMP3_VENV_ACTIVE", "/tmp/venv")
        monkeypatch.setattr("shutil.which", lambda cmd: "/tmp/venv/bin/spotdl" if cmd == "/tmp/venv/bin/spotdl" else None)
        result = _spotdl_bin()
        assert result is not None
        assert "spotdl" in result


class TestSpotdlMode:
    def test_legacy_style_args(self, monkeypatch: pytest.MonkeyPatch) -> None:
        mock_run = MagicMock()
        mock_run.return_value = subprocess.CompletedProcess(
            ["spotdl", "--help"], 0,
            stdout="usage: spotdl query [query ...] [OPTIONS]\n\n  --output-format TEXT",
            stderr="",
        )
        monkeypatch.setattr("core.subprocess.run", mock_run)

        mode = spotdl_mode("/usr/bin/spotdl")
        assert mode == "legacy"

    def test_modern_style_args(self, monkeypatch: pytest.MonkeyPatch) -> None:
        mock_run = MagicMock()
        mock_run.return_value = subprocess.CompletedProcess(
            ["spotdl", "--help"], 0,
            stdout="usage: spotdl download [OPTIONS] [SONG_URLS]...",
            stderr="",
        )
        monkeypatch.setattr("core.subprocess.run", mock_run)

        mode = spotdl_mode("/usr/bin/spotdl")
        assert mode == "modern"

    def test_unknown_style_fallback(self, monkeypatch: pytest.MonkeyPatch) -> None:
        mock_run = MagicMock()
        mock_run.side_effect = FileNotFoundError()
        monkeypatch.setattr("core.subprocess.run", mock_run)

        mode = spotdl_mode("/usr/bin/spotdl")
        assert mode == "modern"
