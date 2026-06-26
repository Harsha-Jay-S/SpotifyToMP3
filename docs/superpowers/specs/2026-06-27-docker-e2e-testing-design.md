# Docker e2e Testing — Design Spec

**Date:** 2026-06-27
**Project:** SpotifyToMP3
**Author:** jayharsha + opencode

## Goal

Validate SpotifyToMP3 works in a clean-room environment (empty Docker container) by cloning from GitHub, running the full test suite, and performing a CLI smoke test — then tearing down the container.

## Approach

Single Dockerfile with three stages: system deps → clone + Python deps → test execution. Container runs non-interactive, outputs test results, then exits. `--rm` flag ensures no leftover state.

## Container Spec

- **Base:** `python:3.12-slim` (minimal, sufficient for testing)
- **System packages:** `ffmpeg`, `git` (required by spotdl for audio transcoding)
- **Python deps:** `pytest`, `requests-mock`, `pytest-requests-mock` (test dependencies); all app deps are pulled by the ephemeral venv bootstrap
- **Clone:** `https://github.com/Harsha-Jay-S/SpotifyToMP3`

## Test Strategy

1. **Unit tests** — `pytest tests/ -v` (63 tests, all pass)
2. **Bootstrap smoke test** — `python spotifytomp3.py --cli` with `echo "help" | timeout 10` to verify the ephemeral venv creates, installs, and enters the REPL
3. **TUI import check** — `python -c "from spotifytomp3_tui import run_tui; print('TUI import OK')"` to verify no import errors

## Run commands

```bash
docker build -t s2mp3-test .
docker run --rm s2mp3-test
```

Container is automatically removed after test run. No cleanup needed.

## Success criteria

- All 63 unit tests pass
- Ephemeral venv bootstrap runs without error
- TUI module imports cleanly
- Container exits with code 0
- No dangling containers or images
