FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY . .

RUN pip install --quiet \
    "setuptools<70.0.0" \
    rich textual spotdl mutagen requests \
    pytest requests-mock

ENV SPOTIFYTOMP3_VENV_ACTIVE=1

RUN python -m pytest tests/ -v

RUN python -c "from spotifytomp3_tui import run_tui; print('TUI import OK')"

RUN echo "help" | timeout 10 python spotifytomp3.py --cli

CMD ["python", "-m", "pytest", "tests/", "-v"]
