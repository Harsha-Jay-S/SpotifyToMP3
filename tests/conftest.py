from __future__ import annotations

import json
from pathlib import Path
from typing import Generator

import pytest
import requests_mock as rm


@pytest.fixture
def core_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    import core
    base = tmp_path / ".spotifytomp3"
    cfg_file = tmp_path / ".spotifytomp3.json"
    history = base / "history.log"
    monkeypatch.setattr(core, "CONFIG_DIR", base)
    monkeypatch.setattr(core, "CONFIG_FILE", cfg_file)
    monkeypatch.setattr(core, "HISTORY_F", history)
    monkeypatch.setattr(core, "MUSIC_DIR", tmp_path / "spotify_songs")
    return base, cfg_file, history


@pytest.fixture
def with_default_config(core_paths: tuple[Path, Path, Path]) -> Path:
    _, cfg_file, _ = core_paths
    cfg = {
        "format": "mp3",
        "bitrate": "320k",
        "threads": 4,
        "overwrite": False,
        "lyrics": True,
        "cover_art": True,
        "auto_genre_folder": True,
        "fallback_genre": "Unknown",
    }
    cfg_file.parent.mkdir(parents=True, exist_ok=True)
    cfg_file.write_text(json.dumps(cfg, indent=2))
    return cfg_file


@pytest.fixture
def mock_spotify_creds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPOTIPY_CLIENT_ID", "test_id")
    monkeypatch.setenv("SPOTIPY_CLIENT_SECRET", "test_secret")


@pytest.fixture
def mock_requests() -> Generator[rm.Mocker, None, None]:
    with rm.Mocker() as m:
        yield m
