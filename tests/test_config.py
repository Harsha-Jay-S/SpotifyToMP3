from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import _as_bool, validated_config, load_config, save_config


class TestAsBool:
    def test_true_values(self) -> None:
        assert _as_bool(True)
        assert _as_bool("true")
        assert _as_bool("yes")
        assert _as_bool("1")
        assert _as_bool("on")
        assert _as_bool(1)

    def test_false_values(self) -> None:
        assert not _as_bool(False)
        assert not _as_bool("false")
        assert not _as_bool("no")
        assert not _as_bool("0")
        assert not _as_bool("off")
        assert not _as_bool(0)

    def test_default_on_none(self) -> None:
        assert _as_bool(None, default=True)
        assert not _as_bool(None, default=False)

    def test_case_insensitive(self) -> None:
        assert _as_bool("True")
        assert _as_bool("TRUE")
        assert _as_bool("YEs")
        assert not _as_bool("FALSE")


class TestValidatedConfig:
    def test_fills_missing_keys_with_defaults(self) -> None:
        cfg = validated_config({})
        assert cfg["format"] == "mp3"
        assert cfg["bitrate"] == "320k"
        assert cfg["threads"] == 4
        assert cfg["overwrite"] is False
        assert cfg["lyrics"] is True
        assert cfg["cover_art"] is True
        assert cfg["auto_genre_folder"] is True
        assert cfg["fallback_genre"] == "Unknown"
        assert cfg["history"] == []

    def test_preserves_valid_values(self) -> None:
        cfg = validated_config({"format": "flac", "bitrate": "128k"})
        assert cfg["format"] == "flac"
        assert cfg["bitrate"] == "128k"

    def test_rejects_invalid_format(self) -> None:
        cfg = validated_config({"format": "wav"})
        assert cfg["format"] == "mp3"

    def test_rejects_invalid_bitrate(self) -> None:
        cfg = validated_config({"bitrate": "999k"})
        assert cfg["bitrate"] == "320k"

    def test_threads_min_one(self) -> None:
        cfg = validated_config({"threads": -5})
        assert cfg["threads"] == 1

    def test_history_must_be_list(self) -> None:
        cfg = validated_config({"history": "not_a_list"})
        assert cfg["history"] == []


class TestLoadConfig:
    def test_returns_defaults_when_no_file(self, core_paths: tuple[Path, Path, Path]) -> None:
        cfg = load_config()
        assert cfg["format"] == "mp3"
        assert cfg["bitrate"] == "320k"

    def test_loads_existing_file(self, with_default_config: Path) -> None:
        cfg = load_config()
        assert cfg["format"] == "mp3"
        assert cfg["bitrate"] == "320k"

    def test_handles_corrupted_json(self, core_paths: tuple[Path, Path, Path]) -> None:
        _, cfg_file, _ = core_paths
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text("{bad json")
        cfg = load_config()
        assert cfg["format"] == "mp3"


class TestSaveConfig:
    def test_writes_to_file(self, with_default_config: Path) -> None:
        save_config({"format": "flac", "bitrate": "128k"})
        saved = json.loads(with_default_config.read_text())
        assert saved["format"] == "flac"
        assert saved["bitrate"] == "128k"

    def test_creates_base_dir(self, core_paths: tuple[Path, Path, Path]) -> None:
        _, cfg_file, _ = core_paths
        assert not cfg_file.exists()
        save_config({"format": "mp3"})
        assert cfg_file.exists()
