#!/usr/bin/env python3
# ─────────────────────────────────────────────────────────────────────────────
#  SpotifyToMP3  ·  v3.0.0
#  Spotify-themed interactive shell — ephemeral venv edition.
#
#  HOW IT WORKS
#  ┌──────────────────────────────────────────────────────────────┐
#  │  1. First launch (no venv):                                  │
#  │     • Creates an isolated venv in /tmp                       │
#  │     • Installs all deps (rich · spotdl · mutagen · requests) │
#  │     • Re-runs THIS file using the venv's Python              │
#  │     • Waits for exit, then WIPES the venv entirely           │
#  │                                                              │
#  │  2. Inside the venv (flag env-var is set):                   │
#  │     • Imports work fine, runs the full interactive shell     │
#  │                                                              │
#  │  Your ~/spotify_songs music is NEVER touched by the cleanup. │
#  └──────────────────────────────────────────────────────────────┘
#
#  License : MIT
# ─────────────────────────────────────────────────────────────────────────────

from __future__ import annotations
import os, sys

# ══════════════════════════════════════════════════════════════════════════════
#  STAGE 0  —  Ephemeral-venv bootstrap
#  Only runs when invoked from the user's real system Python.
#  A sentinel env-var prevents infinite re-entry.
# ══════════════════════════════════════════════════════════════════════════════
_SENTINEL = "SPOTIFYTOMP3_VENV_ACTIVE"

if _SENTINEL not in os.environ:
    import subprocess, shutil, tempfile, time
    from pathlib import Path

    # Plain ANSI — rich not available yet
    if os.name == 'nt':
        os.system("")  # Enable ANSI colors on Windows legacy cmd
    _G  = "\033[38;2;29;185;84m"    # Spotify green
    _W  = "\033[1;37m"              # bold white
    _D  = "\033[38;2;83;83;83m"     # dim gray
    _Y  = "\033[38;2;245;155;35m"   # amber
    _R  = "\033[38;2;233;20;41m"    # red
    _Z  = "\033[0m"                  # reset
    _CL = "\033[2K\r"               # clear line

    SPINNERS = ["⠋","⠙","⠹","⠸","⠼","⠴","⠦","⠧","⠇","⠏"]

    def _spin_run(args: list, label: str) -> int:
        """Run a subprocess while showing a spinner. Returns returncode."""
        proc  = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        frame = 0
        while proc.poll() is None:
            sp = SPINNERS[frame % len(SPINNERS)]
            print(f"\r  {_G}{sp}{_Z}  {label}   ", end="", flush=True)
            time.sleep(0.08)
            frame += 1
        print(_CL, end="")
        return proc.returncode

    # ── Header ─────────────────────────────────────────────────────────────────
    print()
    print(f"{_G}  ┌──────────────────────────────────────────────────────────┐{_Z}")
    print(f"{_G}  │  SpotifyToMP3  v3.0  —  Ephemeral Environment Setup      │{_Z}")
    print(f"{_G}  └──────────────────────────────────────────────────────────┘{_Z}")
    print()
    print(f"  {_D}All packages are installed into a temporary venv in /tmp.{_Z}")
    print(f"  {_D}The venv is automatically wiped the moment you exit.{_Z}")
    print(f"  {_D}Your music in ~/spotify_songs is never affected.{_Z}")
    print()

    # ── Create venv ────────────────────────────────────────────────────────────
    VENV_DIR = Path(tempfile.mkdtemp(prefix="s2mp3_venv_"))
    print(f"  {_G}◌{_Z}  Creating venv → {_D}{VENV_DIR}{_Z}")
    try:
        subprocess.run(
            [sys.executable, "-m", "venv", str(VENV_DIR)],
            check=True, capture_output=True,
        )
        print(f"  {_G}✔{_Z}  venv created")
    except subprocess.CalledProcessError as exc:
        print(f"  {_R}✖  venv creation failed:{_Z}\n{exc.stderr.decode()}")
        shutil.rmtree(VENV_DIR, ignore_errors=True)
        sys.exit(1)

    if os.name == 'nt':
        _pip    = str(VENV_DIR / "Scripts" / "pip.exe")
        _python = str(VENV_DIR / "Scripts" / "python.exe")
        _bin_dir = str(VENV_DIR / "Scripts")
    else:
        _pip    = str(VENV_DIR / "bin" / "pip")
        _python = str(VENV_DIR / "bin" / "python")
        _bin_dir = str(VENV_DIR / "bin")

    # Silently upgrade pip
    subprocess.run([_pip, "install", "--upgrade", "pip", "-q"], capture_output=True)

    # ── Install packages with live spinners ────────────────────────────────────
    PACKAGES = [
        ("setuptools<70.0.0", "Python package tools"),
        ("rich",     "Terminal UI engine"),
        ("textual",  "TUI framework"),
        ("spotdl",   "Spotify → MP3 download engine"),
        ("mutagen",  "ID3 tag reader / writer"),
        ("requests", "HTTP client"),
    ]

    failed: list[str] = []
    for pkg, desc in PACKAGES:
        rc = _spin_run([_pip, "install", pkg, "-q"], f"{_W}{pkg}{_Z}  {_D}{desc}{_Z}")
        if rc == 0:
            print(f"  {_G}✔{_Z}  {_W}{pkg}{_Z}  {_D}{desc}{_Z}")
        else:
            print(f"  {_R}✖{_Z}  {_W}{pkg}{_Z}  {_D}(FAILED){_Z}")
            failed.append(pkg)

    if failed:
        print(f"\n  {_R}✖  Could not install: {', '.join(failed)}{_Z}")
        shutil.rmtree(VENV_DIR, ignore_errors=True)
        sys.exit(1)

    # ── ffmpeg check / auto-download ───────────────────────────────────────────
    if not shutil.which("ffmpeg"):
        rc = _spin_run(
            [_python, "-m", "spotdl", "--download-ffmpeg"],
            f"{_W}ffmpeg{_Z}  {_D}audio transcoder (via spotdl){_Z}",
        )
        if rc == 0:
            print(f"  {_G}✔{_Z}  {_W}ffmpeg{_Z}  {_D}audio transcoder (via spotdl){_Z}")
        else:
            print(f"  {_Y}⚠{_Z}  ffmpeg not found — some audio formats may fail")
    else:
        print(f"  {_G}✔{_Z}  {_W}ffmpeg{_Z}  {_D}{shutil.which('ffmpeg')}{_Z}")

    print()
    print(f"  {_G}✔  Environment ready — launching SpotifyToMP3 …{_Z}")
    print()

    # ── Launch the real shell as a child process inside the venv ──────────────
    env = os.environ.copy()
    env[_SENTINEL]    = str(VENV_DIR)
    env["VIRTUAL_ENV"] = str(VENV_DIR)
    env["PATH"]        = _bin_dir + os.pathsep + env.get("PATH", "")

    try:
        result    = subprocess.run([_python, os.path.abspath(__file__)] + sys.argv[1:], env=env)
        exit_code = result.returncode
    except KeyboardInterrupt:
        exit_code = 130

    # ── Cleanup — always runs, even on crash or Ctrl+C ────────────────────────
    print()
    if VENV_DIR.exists():
        try:
            total_bytes = sum(f.stat().st_size for f in VENV_DIR.rglob("*") if f.is_file())
            mb = total_bytes / (1024 * 1024)
        except Exception:
            mb = 0.0

        def _wipe_venv():
            shutil.rmtree(VENV_DIR, ignore_errors=True)

        print(f"\r  {_G}◌{_Z}  Wiping ephemeral venv ({mb:.1f} MB) …   ", end="")
        _wipe_venv()
        print(f"\r  {_G}✔{_Z}  Ephemeral venv wiped  {_D}({mb:.1f} MB freed){_Z}   ")
    print(f"  {_D}Your music stays in ~/spotify_songs — system packages unchanged.{_Z}")
    print()
    sys.exit(exit_code)


# ══════════════════════════════════════════════════════════════════════════════
#  STAGE 1  —  Full application (only runs inside the venv)
#  Every import below is safe because the venv is guaranteed to have them.
# ══════════════════════════════════════════════════════════════════════════════
import re, json, subprocess, shutil, tempfile, time, base64, threading
try:
    import readline
except ImportError:
    readline = None  # type: ignore

from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from mutagen import File as MutagenFile
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from rich import box
from rich.align import Align
from rich.rule import Rule
from rich.markup import escape
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn

from core import (
    _as_bool, validated_config, load_config, save_config,
    _is_unknown_genre, _norm_text, parse_spotify_url,
    fetch_oembed, spotify_credentials, fetch_spotify_token,
    _spotify_get, fetch_itunes_genre, _track_info_from_api,
    fetch_spotify_track_info, fetch_display_info,
    fetch_spotify_search_tracks, spotify_type_label,
    _spotify_env_hint, _genre_hint,
    _clean_genre, read_audio_tags, genre_folder,
    duration_fmt, _human_size, _genre_icon,
    _spotdl_bin, spotdl_mode, download,
    CONFIG_DIR, HISTORY_F, MUSIC_DIR,
    _TOKEN_CACHE, _ID3V1,
    GENRE_ICONS, ALLOWED_FORMATS, ALLOWED_BITRATES, AUDIO_EXTS,
)

# ─────────────────────────────────────────────────────────────────────────────
#  Constants & Spotify colour palette
# ─────────────────────────────────────────────────────────────────────────────
VERSION     = "3.0.0"
BASE_DIR    = Path.home() / "spotify_songs"
CONFIG_FILE = Path.home() / ".spotifytomp3.json"
HISTORY_F   = Path.home() / ".spotifytomp3_history"
PROMPT_STR  = "[bold #1DB954]spotify2mp3[/bold #1DB954][bold white]>[/bold white] "

GRN = "#1DB954"   # Spotify Green
WHT = "#FFFFFF"   # White
LGY = "#B3B3B3"   # Light Gray
DGY = "#535353"   # Dark Gray
YLW = "#F59B23"   # Amber
RED = "#E91429"   # Red
CYN = "#56B4D3"   # Cyan

console = Console(highlight=False)


# ─────────────────────────────────────────────────────────────────────────────
#  Banner
# ─────────────────────────────────────────────────────────────────────────────
BANNER = r"""
   ██████╗ ██████╗  ██████╗ ████████╗██╗███████╗██╗   ██╗
  ██╔════╝ ██╔══██╗██╔═══██╗╚══██╔══╝██║██╔════╝╚██╗ ██╔╝
  ╚█████╗  ██████╔╝██║   ██║   ██║   ██║█████╗   ╚████╔╝ 
   ╚═══██╗ ██╔═══╝ ██║   ██║   ██║   ██║██╔══╝    ╚██╔╝  
  ██████╔╝ ██║     ╚██████╔╝   ██║   ██║██║        ██║   
  ╚═════╝  ╚═╝      ╚═════╝    ╚═╝   ╚═╝╚═╝        ╚═╝   

       ████████╗ ██████╗     ███╗   ███╗██████╗ ██████╗ 
       ╚══██╔══╝██╔═══██╗    ████╗ ████║██╔══██╗╚════██╗
          ██║   ██║   ██║    ██╔████╔██║██████╔╝ █████╔╝
          ██║   ██║   ██║    ██║╚██╔╝██║██╔═══╝  ╚═══██╗
          ██║   ╚██████╔╝    ██║ ╚═╝ ██║██║     ██████╔╝
          ╚═╝    ╚═════╝     ╚═╝     ╚═╝╚═╝     ╚═════╝ 
"""
TAGLINE = "  🎵  Stream Less · Own More · Vibe Always  🎵"
BUILD   = f"  v{VERSION}  ·  spotdl engine  ·  ephemeral venv  ·  MIT"

# ─────────────────────────────────────────────────────────────────────────────
#  Display helpers
# ─────────────────────────────────────────────────────────────────────────────
def print_banner() -> None:
    console.clear()
    console.print(Align.center(Text(BANNER,  style=f"bold {GRN}")))
    console.print(Align.center(Text(TAGLINE, style=f"italic {LGY}")))
    console.print(Align.center(Text(BUILD,   style=DGY)))
    console.print()
    console.print(Rule(style=GRN))
    console.print()

def print_help() -> None:
    t = Table(title=f"[bold {GRN}]Available Commands[/]",
              box=box.ROUNDED, border_style=GRN, header_style=f"bold {GRN}",
              show_lines=True, expand=True)
    t.add_column("Command",     style=f"bold {WHT}", no_wrap=True, width=28)
    t.add_column("Description", style=LGY)
    t.add_column("Example",     style=f"italic {DGY}")
    rows = [
        ("download <url>",         "Download a track / album / playlist as MP3",
         "download https://open.spotify.com/track/…"),
        ("info <url>",             "Fetch & display Spotify metadata (no download)",
         "info https://open.spotify.com/album/…"),
        ("library",                "Browse ~/spotify_songs by genre with tags",
         "library"),
        ("search <query>",         "Search Spotify for tracks",
         "search billie eilish bad guy"),
        ("settings",               "View current configuration",
         "settings"),
        ("settings set <key> <v>", "Change a setting live",
         "settings set bitrate 192k"),
        ("history",                "Show last 50 downloads",
         "history"),
        ("venv",                   "Show ephemeral venv path & size",
         "venv"),
        ("clear",                  "Clear the screen",
         "clear"),
        ("banner",                 "Redisplay the splash banner",
         "banner"),
        ("exit / quit / q",        "Exit — venv wiped automatically",
         "exit"),
    ]
    for cmd, desc, ex in rows:
        t.add_row(f"[bold {GRN}]{cmd}[/]", desc, ex)
    console.print(); console.print(t); console.print()

def show_info_panel(data: dict, url: str, stype: str) -> None:
    title = data.get("title") or "—"
    artist = data.get("artist") or data.get("author_name") or "—"
    album = data.get("album") or "—"
    year = data.get("year") or "—"
    genre = data.get("genre") or "—"
    duration = data.get("duration") or "—"
    popularity = data.get("popularity") or "—"
    explicit = data.get("explicit") or "—"
    art_url = data.get("art") or data.get("thumbnail_url") or "—"
    link = data.get("spotify_url") or url

    c = Text()
    c.append(f"  {spotify_type_label(stype)}\n\n", style=f"bold {GRN}")
    rows = [
        ("Title", title, f"bold {WHT}"),
        ("Artist", artist, WHT),
        ("Album", album, WHT),
        ("Year", year, WHT),
        ("Genre", genre, WHT),
        ("Duration", duration, WHT),
        ("Popularity", popularity, WHT),
        ("Explicit", explicit, WHT),
    ]
    for k, v, st in rows:
        c.append(f"  {k:<11}", style=f"bold {LGY}")
        c.append(f"{escape(str(v))}\n", style=st)

    c.append(f"  {'URL':<11}", style=f"bold {LGY}")
    c.append(f"{escape(str(link))}\n", style=f"bold underline {WHT}")
    c.append(f"  {'Art':<11}", style=f"bold {LGY}")
    c.append(f"{escape(str(art_url))}\n", style=f"bold underline {WHT}")
    console.print(Panel(c, title=f"[bold {GRN}]🔍 Spotify Info[/]",
                        border_style=GRN, box=box.ROUNDED, padding=(1,2)))

def show_track_card(info: dict, path: Path) -> None:
    icon = _genre_icon(info.get("genre") or "Unknown")
    c = Text()
    c.append(f"\n  🎵  {escape(str(info.get('title', path.stem)))}\n\n", style=f"bold {WHT}")
    for k, v in [("Artist", info.get("artist","—")), ("Album", info.get("album","—")),
                 ("Year", info.get("year","—")), ("Genre", f"{icon} {info.get('genre','—')}"),
                 ("Duration", duration_fmt(info.get("duration"))), ("File", str(path))]:
        c.append(f"  {k:<10}", style=f"bold {LGY}")
        c.append(f"{escape(str(v))}\n",     style=WHT)
    console.print(Panel(c, title=f"[bold {GRN}]✅ Downloaded[/]",
                        border_style=GRN, box=box.ROUNDED, padding=(0,1)))

def err(msg: str)      -> None: console.print(f"  [bold {RED}]✖  {escape(msg)}[/]")
def ok(msg: str)       -> None: console.print(f"  [bold {GRN}]✔  {escape(msg)}[/]")
def info_msg(msg: str) -> None: console.print(f"  [bold {CYN}]ℹ  {escape(msg)}[/]")
def warn(msg: str)     -> None: console.print(f"  [bold {YLW}]⚠  {escape(msg)}[/]")

# ─────────────────────────────────────────────────────────────────────────────
#  Core: Info
# ─────────────────────────────────────────────────────────────────────────────
def do_info(url: str) -> None:
    parsed = parse_spotify_url(url)
    if not parsed:
        err("Not a valid Spotify URL.")
        return
    stype, _sid = parsed
    console.print()
    with console.status(f"[bold {GRN}]Fetching info …[/]", spinner="dots"):
        display_info, has_api_info = fetch_display_info(url, stype)

    if display_info:
        show_info_panel(display_info, url, stype)
        if not has_api_info:
            warn("Showing limited metadata from oEmbed only.")
            warn(_spotify_env_hint())
    else:
        err("Could not fetch info. Check your internet connection.")

# ─────────────────────────────────────────────────────────────────────────────
#  Core: Library
# ─────────────────────────────────────────────────────────────────────────────
def do_library() -> None:
    if not BASE_DIR.exists():
        warn("Library is empty. Download something first!"); return
    genres   = sorted([d for d in BASE_DIR.iterdir() if d.is_dir()], key=lambda d: d.name.lower())
    root_audio = sorted(p for p in BASE_DIR.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS)
    total_f  = total_b = 0

    console.print()
    console.print(Panel(f"[bold {GRN}]📂  {BASE_DIR}[/]",
                        title=f"[bold {WHT}]Your Library[/]",
                        border_style=GRN, box=box.ROUNDED))
    console.print()

    def _render(name: str, files: list[Path]) -> None:
        nonlocal total_f, total_b
        t = Table(title=f"[bold {WHT}]{_genre_icon(name)}  {name}[/]",
                  box=box.SIMPLE_HEAD, border_style=DGY, header_style=f"bold {GRN}",
                  show_lines=False, expand=True)
        t.add_column("#",      style=DGY,           width=4, no_wrap=True)
        t.add_column("Title",  style=f"bold {WHT}", ratio=35)
        t.add_column("Artist", style=LGY,           ratio=20)
        t.add_column("Album",  style=DGY,           ratio=20)
        t.add_column("Dur",    style=CYN,           width=7, no_wrap=True)
        t.add_column("Size",   style=YLW,           width=8, no_wrap=True)
        for i, audio_file in enumerate(files, 1):
            tags = read_audio_tags(audio_file)
            sz   = audio_file.stat().st_size
            total_f += 1; total_b += sz
            t.add_row(str(i), tags.get("title") or audio_file.stem,
                       tags.get("artist") or "—", tags.get("album") or "—",
                       duration_fmt(tags.get("duration")), _human_size(sz))
        console.print(t); console.print()

    for gd in genres:
        files = sorted(p for p in gd.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS)
        if files: _render(gd.name, files)
    if root_audio: _render("(uncategorized)", root_audio)
    if total_f == 0:
        info_msg("Library is empty - use download <url> to add tracks.")
    else:
        console.print(Rule(style=GRN))
        console.print(f"  [bold {GRN}]{total_f}[/] track(s)  ·  [bold {WHT}]{_human_size(total_b)}[/] total\n")

# ─────────────────────────────────────────────────────────────────────────────
#  Core: Search
# ─────────────────────────────────────────────────────────────────────────────
def do_search(query: str) -> None:
    if not query.strip():
        err("Please provide a search query."); return
    console.print()
    info_msg(f"Searching Spotify for: {query}")
    console.print()
    if not spotify_credentials():
        warn(_spotify_env_hint())
        return

    tracks = fetch_spotify_search_tracks(query, limit=10)
    if not tracks:
        warn("No tracks found or Spotify API unavailable.")
        return

    t = Table(box=box.ROUNDED, border_style=GRN, header_style=f"bold {GRN}",
              show_lines=True, expand=True)
    t.add_column("#",        style=DGY,           width=4)
    t.add_column("Title",    style=f"bold {WHT}", ratio=30)
    t.add_column("Artist",   style=LGY,           ratio=22)
    t.add_column("Album",    style=DGY,           ratio=22)
    t.add_column("Dur",      style=CYN,           width=7)
    t.add_column("URL",      style=f"bold underline {WHT}", ratio=29)
    for i, tr in enumerate(tracks, 1):
        t.add_row(
            str(i),
            escape(str(tr.get("title", "—"))),
            escape(str(tr.get("artist", "—"))),
            escape(str(tr.get("album", "—"))),
            escape(str(tr.get("duration", "—"))),
            escape(str(tr.get("spotify_url", "—"))),
        )
    console.print(t)
    console.print()
    info_msg("To download: download <URL>")

# ─────────────────────────────────────────────────────────────────────────────
#  Core: Settings
# ─────────────────────────────────────────────────────────────────────────────
_SDESC = {
    "format":            "Output format  (mp3 / flac / ogg)",
    "bitrate":           "MP3 bitrate    (128k / 192k / 256k / 320k)",
    "threads":           "Parallel download threads",
    "overwrite":         "Overwrite existing files",
    "lyrics":            "Embed lyrics in ID3 tags",
    "cover_art":         "Embed album cover art",
    "auto_genre_folder": "Sort downloads into genre sub-folders",
    "fallback_genre":    "Folder name when genre tag is missing",
}

def do_settings(args: list[str], cfg: dict) -> None:
    if args and args[0] == "set" and len(args) == 3:
        key, val = args[1], args[2]
        if key not in DEFAULT_CONFIG:
            err(f"Unknown setting: {key}"); return
        orig = DEFAULT_CONFIG[key]
        if isinstance(orig, bool):
            v_lower = val.lower()
            if v_lower not in ("true","1","yes","on","false","0","no","off"):
                err(f"Expected boolean for {key}"); return
            vc = v_lower in ("true","1","yes","on")
        elif isinstance(orig, int):
            try: vc = int(val)
            except ValueError: err(f"Expected integer for {key}"); return
        else:
            if key == "format":
                candidate = val.strip().lower()
                if candidate not in ALLOWED_FORMATS:
                    err(f"Expected one of: {', '.join(sorted(ALLOWED_FORMATS))}"); return
                vc = candidate
            elif key == "bitrate":
                candidate = val.strip().lower()
                if candidate not in ALLOWED_BITRATES:
                    err(f"Expected one of: {', '.join(sorted(ALLOWED_BITRATES))}"); return
                vc = candidate
            else:
                vc = val
        cfg[key] = vc; save_config(cfg)
        ok(f"{key} -> {vc}"); return
    t = Table(title=f"[bold {GRN}]⚙  Current Settings[/]",
              box=box.ROUNDED, border_style=GRN, header_style=f"bold {GRN}",
              show_lines=True, expand=True)
    t.add_column("Key",         style=f"bold {WHT}", ratio=30)
    t.add_column("Value",       style=GRN,           ratio=20)
    t.add_column("Description", style=LGY,           ratio=50)
    for k, v in cfg.items():
        if k == "history": continue
        t.add_row(k, str(v), _SDESC.get(k,""))
    console.print(); console.print(t); console.print()
    info_msg("Change: settings set <key> <value>"); console.print()

# ─────────────────────────────────────────────────────────────────────────────
#  Core: History
# ─────────────────────────────────────────────────────────────────────────────
def do_history(cfg: dict) -> None:
    h = cfg.get("history", [])
    if not h: info_msg("No download history yet."); return
    t = Table(title=f"[bold {GRN}]🕑 Download History[/]",
              box=box.ROUNDED, border_style=GRN, header_style=f"bold {GRN}",
              show_lines=True, expand=True)
    t.add_column("#",    style=DGY,            width=4)
    t.add_column("Time", style=LGY,            width=20, no_wrap=True)
    t.add_column("File", style=f"bold {WHT}",  ratio=50)
    t.add_column("URL",  style=f"dim {CYN}",   ratio=50)
    for i, e in enumerate(h[:20], 1):
        t.add_row(
            str(i),
            escape(str(e.get("time","?"))),
            escape(Path(e.get("file","" )).name),
            escape(str(e.get("url",""))),
        )
    console.print(); console.print(t); console.print()

# ─────────────────────────────────────────────────────────────────────────────
#  Core: Venv status
# ─────────────────────────────────────────────────────────────────────────────
def do_venv_info() -> None:
    venv = os.environ.get(_SENTINEL, "?")
    vp   = Path(venv) if venv != "?" else None
    size = "?"
    if vp and vp.exists():
        try:
            size = _human_size(sum(f.stat().st_size for f in vp.rglob("*") if f.is_file()))
        except Exception:
            pass
    c = Text()
    c.append("\n  🐍  Ephemeral venv\n\n",          style=f"bold {GRN}")
    c.append("  Path     ", style=f"bold {LGY}"); c.append(f"{venv}\n",  style=f"dim {CYN}")
    c.append("  Python   ", style=f"bold {LGY}"); c.append(f"{sys.executable}\n", style=WHT)
    c.append("  Size     ", style=f"bold {LGY}"); c.append(f"{size}\n",  style=YLW)
    c.append("  Fate     ", style=f"bold {LGY}")
    c.append("Wiped automatically when you type exit\n", style=f"italic {RED}")
    c.append("\n  Your music in ~/spotify_songs is NOT affected.\n", style=LGY)
    console.print(Panel(c, title=f"[bold {GRN}]🧹 Ephemeral Venv[/]",
                        border_style=GRN, box=box.ROUNDED, padding=(0,1)))

# ─────────────────────────────────────────────────────────────────────────────
#  Core: Download
# ─────────────────────────────────────────────────────────────────────────────
def do_download(url: str, cfg: dict) -> None:
    parsed = parse_spotify_url(url)
    if not parsed:
        err("Not a valid Spotify URL.")
        return
    stype, _sid = parsed
    console.print()
    info_msg(f"Downloading {stype} from {url}")
    with Progress(
        SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
        BarColumn(), TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console, transient=True,
    ) as progress:
        task = progress.add_task(f"[bold {GRN}]Preparing…[/]", total=100)
        try:
            results, meta = download(url, cfg, lambda s, p: progress.update(task, description=f"[bold {GRN}]{s}[/]", completed=p))
        except Exception as e:
            err(f"Download failed: {e}")
            return
    for r in results:
        show_track_card(r.get("tags", r), Path(r.get("file", ".")))
    ok(f"Saved {len(results)} file(s) under {BASE_DIR}")
    console.print()

# ─────────────────────────────────────────────────────────────────────────────
#  Core: Shell — readline + main loop
# ─────────────────────────────────────────────────────────────────────────────
COMMANDS = ["download","info","library","search","settings","history",
            "venv","clear","banner","help","exit","quit","q"]

def _completer(text: str, state: int) -> Optional[str]:
    opts = [c for c in COMMANDS if c.startswith(text)]
    return opts[state] if state < len(opts) else None

def _setup_readline() -> None:
    if not readline: return
    readline.set_completer(_completer)
    if "libedit" in getattr(readline, "__doc__", "").lower() or sys.platform == 'darwin':
        readline.parse_and_bind("bind ^I rl_complete")
    else:
        readline.parse_and_bind("tab: complete")
    if HISTORY_F.exists():
        try: readline.read_history_file(str(HISTORY_F))
        except Exception: pass
    readline.set_history_length(500)

def _save_readline() -> None:
    if not readline: return
    try: readline.write_history_file(str(HISTORY_F))
    except Exception: pass

def shell() -> None:
    cfg = load_config()
    _setup_readline()
    print_banner()

    BASE_DIR.mkdir(parents=True, exist_ok=True)
    lib_count = sum(1 for _ in BASE_DIR.rglob("*.mp3"))
    venv_path = os.environ.get(_SENTINEL, "?")

    console.print(
        f"  [bold {GRN}]Library[/] [{DGY}]{BASE_DIR}[/]  "
        f"[bold {GRN}]{lib_count}[/] [{LGY}]track(s)[/]"
    )
    console.print(
        f"  [bold {GRN}]Venv[/]    [{DGY}]{venv_path}[/]  "
        f"[italic {RED}](wiped on exit)[/]"
    )
    console.print(
        f"\n  [{DGY}]Tab-complete  ·  ↑↓ history  ·  type [bold {GRN}]help[/] for all commands[/]"
    )
    console.print()

    while True:
        try:
            raw = console.input(PROMPT_STR).strip()
        except (EOFError, KeyboardInterrupt):
            console.print(); _goodbye(); break

        if not raw:
            continue

        parts   = raw.split(None, 1)
        cmd     = parts[0].lower()
        rest    = parts[1].strip() if len(parts) > 1 else ""

        if cmd in ("exit","quit","q"):      _goodbye(); break
        elif cmd in ("help","?"):            print_help()
        elif cmd == "banner":               print_banner()
        elif cmd == "clear":                console.clear()
        elif cmd == "download":
            do_download(rest, cfg) if rest else err("Usage: download <spotify_url>")
        elif cmd == "info":
            do_info(rest) if rest else err("Usage: info <spotify_url>")
        elif cmd == "search":               do_search(rest)
        elif cmd == "library":              do_library()
        elif cmd == "history":              do_history(cfg)
        elif cmd == "settings":             do_settings(rest.split(), cfg)
        elif cmd == "venv":                 do_venv_info()
        else:
            err(f"Unknown command: {cmd} - type help to see all commands.")

    _save_readline()

def _goodbye() -> None:
    console.print()
    console.print(Panel(
        Align.center(Text(
            "Thanks for using SpotifyToMP3 🎵  Vibe on!\n"
            "Ephemeral venv is being wiped now …",
            style=f"bold {GRN}",
        )),
        border_style=GRN, box=box.ROUNDED, padding=(1,4),
    ))
    console.print()

# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if "--cli" in sys.argv:
        sys.argv.remove("--cli")
        shell()
    else:
        from spotifytomp3_tui import run_tui
        run_tui()
