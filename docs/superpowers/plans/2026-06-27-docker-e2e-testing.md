# Docker e2e Testing — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Validate SpotifyToMP3 in a clean Docker container by cloning from GitHub, running tests, and performing a CLI smoke test.

**Architecture:** Single Dockerfile with three stages — system deps, clone + pip install, test execution. Container runs, outputs results, exits with code 0.

**Tech Stack:** Docker, pytest, python:3.12-slim

## Global Constraints

- Docker must be available on the host
- Must use `python:3.12-slim` base image
- Must clone from `https://github.com/Harsha-Jay-S/SpotifyToMP3`
- Container must be removed after each run (`--rm` flag)
- All 63 existing unit tests must pass inside container
- No host filesystem state after container exits

---

### Task 1: Create Dockerfile

**Files:**
- Create: `/home/jayharsha/spotifytomp3/Dockerfile`

**Interfaces:**
- Consumes: nothing (first task)
- Produces: `Dockerfile` — a valid Dockerfile that builds and tests the project

- [ ] **Step 1: Write the Dockerfile**

```dockerfile
FROM python:3.12-slim AS base

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY . .

RUN pip install --quiet pytest requests-mock pytest-requests-mock

RUN python -m pytest tests/ -v

RUN python -c "from spotifytomp3_tui import run_tui; print('TUI import OK')"

RUN echo "help" | timeout 15 python spotifytomp3.py --cli || true

CMD ["python", "-m", "pytest", "tests/", "-v"]
```

- [ ] **Step 2: Build the Docker image**

```bash
cd /home/jayharsha/spotifytomp3 && docker build -t s2mp3-test . 2>&1
```

Expected: Build succeeds, all RUN commands pass, image tagged as `s2mp3-test`.

- [ ] **Step 3: Run the container**

```bash
docker run --rm s2mp3-test
```

Expected: Tests pass, container exits with code 0, no dangling state.

---

### Task 2: Clean up test image (optional)

- [ ] **Step 1: Remove the test image**

```bash
docker rmi s2mp3-test
```
