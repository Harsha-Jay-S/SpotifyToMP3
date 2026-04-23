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

# ─────────────────────────────────────────────────────────────────────────────
#  Constants & Spotify colour palette
# ─────────────────────────────────────────────────────────────────────────────
VERSION     = "3.0.0"
BASE_DIR    = Path.home() / "spotify_songs"
CONFIG_FILE = Path.home() / ".spotifytomp3.json"
HISTORY_F   = Path.home() / ".spotifytomp3_history"
PROMPT_STR  = "[bold #1DB954]spotify2mp3[/bold #1DB954][bold white]>[/bold white] "
ALLOWED_FORMATS = {"mp3", "flac", "ogg"}
ALLOWED_BITRATES = {"128k", "192k", "256k", "320k"}
AUDIO_EXTS = {".mp3", ".flac", ".ogg", ".opus", ".m4a", ".mp4", ".aac", ".wav"}

GRN = "#1DB954"   # Spotify Green
WHT = "#FFFFFF"   # White
LGY = "#B3B3B3"   # Light Gray
DGY = "#535353"   # Dark Gray
YLW = "#F59B23"   # Amber
RED = "#E91429"   # Red
CYN = "#56B4D3"   # Cyan

console = Console(highlight=False)

GENRE_ICONS: dict[str, str] = {
    "pop":"🎵","rock":"🎸","hip-hop":"🎤","rap":"🎤","r&b":"🎶","soul":"🎶",
    "jazz":"🎷","blues":"🎷","classical":"🎻","electronic":"🎛️","dance":"🎛️",
    "edm":"🎛️","country":"🤠","folk":"🪕","metal":"⚡","punk":"⚡",
    "indie":"🌿","alternative":"🌿","latin":"🌴","reggae":"🌴",
    "k-pop":"✨","anime":"🌸","unknown":"🎧",
}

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
#  Config
# ─────────────────────────────────────────────────────────────────────────────
DEFAULT_CONFIG: dict = {
    "format":"mp3","bitrate":"320k","threads":4,
    "overwrite":False,"lyrics":True,"cover_art":True,
    "auto_genre_folder":True,"fallback_genre":"Unknown","history":[],
}

def _as_bool(value: object, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        v = value.strip().lower()
        if v in ("true", "1", "yes", "on"):
            return True
        if v in ("false", "0", "no", "off"):
            return False
    return default

def _validated_config(cfg: dict) -> dict:
    clean = DEFAULT_CONFIG.copy()
    if isinstance(cfg, dict):
        clean.update(cfg)

    fmt = str(clean.get("format", DEFAULT_CONFIG["format"])).strip().lower()
    clean["format"] = fmt if fmt in ALLOWED_FORMATS else DEFAULT_CONFIG["format"]

    bitrate = str(clean.get("bitrate", DEFAULT_CONFIG["bitrate"])).strip().lower()
    clean["bitrate"] = bitrate if bitrate in ALLOWED_BITRATES else DEFAULT_CONFIG["bitrate"]

    try:
        threads = int(clean.get("threads", DEFAULT_CONFIG["threads"]))
    except (TypeError, ValueError):
        threads = DEFAULT_CONFIG["threads"]
    clean["threads"] = max(1, threads)

    for key in ("overwrite", "lyrics", "cover_art", "auto_genre_folder"):
        clean[key] = _as_bool(clean.get(key, DEFAULT_CONFIG[key]), DEFAULT_CONFIG[key])

    fallback = str(clean.get("fallback_genre", DEFAULT_CONFIG["fallback_genre"])).strip()
    clean["fallback_genre"] = fallback or DEFAULT_CONFIG["fallback_genre"]
    clean["history"] = clean.get("history", []) if isinstance(clean.get("history", []), list) else []
    return clean

def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE) as f:
                return _validated_config({**DEFAULT_CONFIG, **json.load(f)})
        except Exception:
            pass
    return _validated_config(DEFAULT_CONFIG)

def save_config(cfg: dict) -> None:
    with open(CONFIG_FILE, "w") as f:
        json.dump(_validated_config(cfg), f, indent=2)

# ─────────────────────────────────────────────────────────────────────────────
#  Spotify URL helpers
# ─────────────────────────────────────────────────────────────────────────────
SPOTIFY_RE = re.compile(
    r"^https?://open\.spotify\.com/(track|album|playlist|artist)/([A-Za-z0-9]+)(?:[/?#].*)?$",
    re.IGNORECASE,
)
SPOTIPY_CLIENT_ID_ENV = "SPOTIPY_CLIENT_ID"
SPOTIPY_CLIENT_SECRET_ENV = "SPOTIPY_CLIENT_SECRET"
_TOKEN_CACHE: dict[str, object] = {"value": "", "expires_at": 0.0}

def _is_unknown_genre(genre: Optional[str]) -> bool:
    if genre is None:
        return True
    g = str(genre).strip().lower()
    return g in ("", "—", "-", "unknown", "none", "null", "n/a")

def _norm_text(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())

def parse_spotify_url(url: str) -> Optional[tuple[str, str]]:
    m = SPOTIFY_RE.match(url.strip())
    return (m.group(1).lower(), m.group(2)) if m else None

def fetch_oembed(url: str) -> Optional[dict]:
    try:
        r = requests.get("https://open.spotify.com/oembed", params={"url": url}, timeout=8)
        return r.json() if r.ok else None
    except Exception:
        return None

def spotify_credentials() -> Optional[tuple[str, str]]:
    cid = os.environ.get(SPOTIPY_CLIENT_ID_ENV, "").strip()
    csec = os.environ.get(SPOTIPY_CLIENT_SECRET_ENV, "").strip()
    return (cid, csec) if cid and csec else None

def fetch_spotify_token() -> Optional[str]:
    cached = str(_TOKEN_CACHE.get("value") or "")
    exp = float(_TOKEN_CACHE.get("expires_at") or 0.0)
    if cached and time.time() < exp - 20:
        return cached

    creds = spotify_credentials()
    if not creds:
        return None
    cid, csec = creds

    auth = base64.b64encode(f"{cid}:{csec}".encode("utf-8")).decode("ascii")
    try:
        token_rsp = requests.post(
            "https://accounts.spotify.com/api/token",
            data={"grant_type": "client_credentials"},
            headers={"Authorization": f"Basic {auth}"},
            timeout=8,
        )
        if not token_rsp.ok:
            return None
        data = token_rsp.json()
        token = data.get("access_token")
        expires_in = int(data.get("expires_in") or 0)
        if not token:
            return None
        _TOKEN_CACHE["value"] = token
        _TOKEN_CACHE["expires_at"] = time.time() + max(expires_in, 60)
        return str(token)
    except Exception:
        return None

def _spotify_get(path: str, token: str, params: Optional[dict] = None) -> Optional[dict]:
    try:
        rsp = requests.get(
            f"https://api.spotify.com{path}",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
            timeout=8,
        )
        if not rsp.ok:
            return None
        return rsp.json()
    except Exception:
        return None

def fetch_itunes_genre(title: str, artist: str = "") -> Optional[str]:
    if not title.strip():
        return None
    query = f"{title} {artist}".strip()
    try:
        rsp = requests.get(
            "https://itunes.apple.com/search",
            params={"term": query, "entity": "song", "limit": "8"},
            timeout=8,
        )
        if not rsp.ok:
            return None
        items = rsp.json().get("results") or []
        if not items:
            return None

        nt = _norm_text(title)
        na = _norm_text(artist)
        for item in items:
            g = item.get("primaryGenreName")
            if not g:
                continue
            it = _norm_text(str(item.get("trackName") or ""))
            ia = _norm_text(str(item.get("artistName") or ""))
            title_ok = bool(nt) and (nt in it or it in nt)
            artist_ok = (not na) or (na in ia or ia in na)
            if title_ok and artist_ok:
                return str(g)

        first = items[0].get("primaryGenreName")
        return str(first) if first else None
    except Exception:
        return None

def _track_info_from_api(track: dict, genre: str = "—") -> dict:
    album = track.get("album") or {}
    artists_list = track.get("artists") or []
    artists = ", ".join(a.get("name", "") for a in artists_list if a.get("name"))
    images = album.get("images") or []
    art_url = images[0].get("url") if images and isinstance(images[0], dict) else None
    release = album.get("release_date") or ""
    year = release[:4] if release else ""
    return {
        "title": track.get("name") or "—",
        "artist": artists or "—",
        "album": album.get("name") or "—",
        "year": year or "—",
        "genre": genre,
        "duration": duration_fmt(int((track.get("duration_ms") or 0) / 1000)) if track.get("duration_ms") else "—",
        "popularity": str(track.get("popularity", "—")),
        "explicit": "Yes" if track.get("explicit") else "No",
        "art": art_url,
        "track_number": str(track.get("track_number", "—")),
        "disc_number": str(track.get("disc_number", "—")),
        "spotify_url": ((track.get("external_urls") or {}).get("spotify") or "—"),
    }

def fetch_spotify_track_info(track_id: str) -> Optional[dict]:
    token = fetch_spotify_token()
    if not token:
        return None

    track = _spotify_get(f"/v1/tracks/{track_id}", token)
    if not track:
        return None

    artists_list = track.get("artists") or []
    artists_text = ", ".join(a.get("name", "") for a in artists_list if a.get("name"))
    first_artist_id = artists_list[0].get("id") if artists_list and isinstance(artists_list[0], dict) else None

    genres = "—"
    if first_artist_id:
        artist_data = _spotify_get(f"/v1/artists/{first_artist_id}", token)
        if artist_data:
            g = artist_data.get("genres") or []
            genres = ", ".join(g[:3]) if g else "—"

    if _is_unknown_genre(genres):
        alt_genre = fetch_itunes_genre(str(track.get("name") or ""), artists_text)
        if alt_genre:
            genres = alt_genre

    return _track_info_from_api(track, genres)

def fetch_display_info(url: str, stype: str) -> tuple[Optional[dict], bool]:
    oembed = fetch_oembed(url)
    if stype == "track":
        parsed = parse_spotify_url(url)
        if parsed and spotify_credentials():
            api_info = fetch_spotify_track_info(parsed[1])
            if api_info:
                return ({**(oembed or {}), **api_info}, True)
    return (oembed, False)

def fetch_spotify_search_tracks(query: str, limit: int = 10) -> list[dict]:
    token = fetch_spotify_token()
    if not token:
        return []

    data = _spotify_get(
        "/v1/search",
        token,
        params={"q": query, "type": "track", "limit": str(limit)},
    )
    if not data:
        return []

    items = ((data.get("tracks") or {}).get("items")) or []
    return [_track_info_from_api(t) for t in items if isinstance(t, dict)]

def _spotify_env_hint() -> str:
    return (
        f"Set env vars {SPOTIPY_CLIENT_ID_ENV} and {SPOTIPY_CLIENT_SECRET_ENV} "
        f"to enable Spotify API metadata."
    )

def _genre_hint() -> str:
    return "Genre fallback source: iTunes Search API when Spotify has no artist genre."

def spotify_type_label(t: str) -> str:
    return {"track":"🎵 Track","album":"💿 Album",
            "playlist":"📋 Playlist","artist":"🎤 Artist"}.get(t, t.title())

# ─────────────────────────────────────────────────────────────────────────────
#  ID3 / mutagen helpers
# ─────────────────────────────────────────────────────────────────────────────
_ID3V1: list[str] = [
    "Blues","Classic Rock","Country","Dance","Disco","Funk","Grunge","Hip-Hop",
    "Jazz","Metal","New Age","Oldies","Other","Pop","R&B","Rap","Reggae","Rock",
    "Techno","Industrial","Alternative","Ska","Death Metal","Pranks","Soundtrack",
    "Euro-Techno","Ambient","Trip-Hop","Vocal","Jazz+Funk","Fusion","Trance",
    "Classical","Instrumental","Acid","House","Game","Sound Clip","Gospel","Noise",
    "AlternRock","Bass","Soul","Punk","Space","Meditative","Instrumental Pop",
    "Instrumental Rock","Ethnic","Gothic","Darkwave","Techno-Industrial","Electronic",
    "Pop-Folk","Eurodance","Dream","Southern Rock","Comedy","Cult","Gangsta","Top 40",
    "Christian Rap","Pop/Funk","Jungle","Native American","Cabaret","New Wave",
    "Psychadelic","Rave","Showtunes","Trailer","Lo-Fi","Tribal","Acid Punk",
    "Acid Jazz","Polka","Retro","Musical","Rock & Roll","Hard Rock",
]

def _clean_genre(raw: str) -> str:
    raw = raw.strip()
    if not raw or raw.lower() in ("","none","null"):
        return "Unknown"
    m = re.match(r"\((\d+)\)", raw)
    if m:
        idx = int(m.group(1))
        return _ID3V1[idx] if idx < len(_ID3V1) else "Unknown"
    return raw.split(";")[0].split("/")[0].strip() or "Unknown"

def read_audio_tags(path: Path) -> dict:
    info: dict = {k: None for k in ("title","artist","album","year","genre","duration")}
    try:
        audio = MutagenFile(path)
        if not audio:
            return info
        tags = getattr(audio, "tags", None) or {}
        title = tags.get("TIT2", path.stem)
        artist = tags.get("TPE1", "Unknown")
        album = tags.get("TALB", "")
        year = tags.get("TDRC", "")
        genre = tags.get("TCON", "")
        info["title"] = str(title)
        info["artist"] = str(artist)
        info["album"] = str(album)
        info["year"] = str(year)
        info["genre"] = _clean_genre(str(genre))
        length = getattr(getattr(audio, "info", None), "length", None)
        if length is not None:
            info["duration"] = int(length)
    except Exception:
        pass
    return info

def genre_folder(genre: str) -> str:
    return re.sub(r'[<>:"/\\|?*]', "", genre).strip() or "Unknown"

def duration_fmt(secs: Optional[int]) -> str:
    if secs is None: return "?"
    m, s = divmod(int(secs), 60)
    return f"{m}:{s:02d}"

def _human_size(b: int) -> str:
    for u in ("B","KB","MB","GB"):
        if b < 1024: return f"{b:.1f} {u}"
        b //= 1024  # type: ignore
    return f"{b:.1f} TB"

def _genre_icon(genre: str) -> str:
    g = genre.lower()
    for k, ic in GENRE_ICONS.items():
        if k in g: return ic
    return GENRE_ICONS["unknown"]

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
#  spotdl binary — resolved to venv's own copy
# ─────────────────────────────────────────────────────────────────────────────
def _spotdl_bin() -> str:
    venv = os.environ.get(_SENTINEL, "")
    if venv:
        if os.name == 'nt':
            c = Path(venv) / "Scripts" / "spotdl.exe"
        else:
            c = Path(venv) / "bin" / "spotdl"
        if c.exists():
            return str(c)
    return shutil.which("spotdl") or "spotdl"

def _run_spotdl(args: list[str]) -> subprocess.CompletedProcess[str]:
    runner = (
        "import asyncio,sys;"
        "from spotdl import console_entry_point;"
        "asyncio.set_event_loop(asyncio.new_event_loop());"
        "sys.argv=['spotdl',*sys.argv[1:]];"
        "raise SystemExit(console_entry_point())"
    )
    return subprocess.run([sys.executable, "-c", runner, *args], text=True, capture_output=True)

def _run_spotdl_with_progress(args: list[str], label: str) -> subprocess.CompletedProcess[str]:
    runner = (
        "import asyncio,sys;"
        "from spotdl import console_entry_point;"
        "asyncio.set_event_loop(asyncio.new_event_loop());"
        "sys.argv=['spotdl',*sys.argv[1:]];"
        "raise SystemExit(console_entry_point())"
    )
    cmd = [sys.executable, "-c", runner, *args]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1
    )
    stdout_chunks: list[str] = []
    stderr_chunks: list[str] = []

    def _drain(stream: object, sink: list[str]) -> None:
        if stream is None:
            return
        try:
            while True:
                chunk = stream.read(1024)
                if not chunk:
                    break
                sink.append(chunk)
        except Exception:
            pass

    out_t = threading.Thread(target=_drain, args=(proc.stdout, stdout_chunks), daemon=True)
    err_t = threading.Thread(target=_drain, args=(proc.stderr, stderr_chunks), daemon=True)
    out_t.start()
    err_t.start()

    try:
        with Progress(
            SpinnerColumn(style=GRN),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=28, complete_style=GRN, finished_style=GRN),
            TimeElapsedColumn(),
            console=console,
            transient=True,
        ) as progress:
            task = progress.add_task(f"Downloading {label}…", total=100)
            phase = 0
            while proc.poll() is None:
                phase = (phase + 2) % 100
                progress.update(task, completed=phase)
                time.sleep(0.12)
            progress.update(task, completed=100)
        proc.wait()
    except KeyboardInterrupt:
        proc.kill()
        proc.wait()
        raise
    finally:
        out_t.join(timeout=1)
        err_t.join(timeout=1)

    return subprocess.CompletedProcess(cmd, proc.returncode, "".join(stdout_chunks), "".join(stderr_chunks))

def _spotdl_mode(bin_path: str) -> str:
    try:
        help_out = subprocess.run(
            [bin_path, "--help"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        txt = (help_out.stdout + "\n" + help_out.stderr).lower()
        if "query [query ...]" in txt and "--output-format" in txt:
            return "legacy"
    except Exception:
        pass
    return "modern"

# ─────────────────────────────────────────────────────────────────────────────
#  Core: Download
# ─────────────────────────────────────────────────────────────────────────────
def do_download(url: str, cfg: dict) -> None:
    cfg = _validated_config(cfg)
    parsed = parse_spotify_url(url)
    if not parsed:
        err("Not a valid Spotify URL.  Example: https://open.spotify.com/track/<id>")
        return
    stype, _ = parsed
    BASE_DIR.mkdir(parents=True, exist_ok=True)

    console.print()
    with console.status(f"[bold {GRN}]Fetching Spotify metadata …[/]", spinner="dots"):
        display_info, _ = fetch_display_info(url, stype)
    if display_info:
        show_info_panel(display_info, url, stype)
    else:
        warn("Could not reach Spotify oEmbed — proceeding anyway.")

    with tempfile.TemporaryDirectory(prefix="s2mp3_dl_") as tmpdir:
        tmp = Path(tmpdir)
        spotdl = _spotdl_bin()
        mode = _spotdl_mode(spotdl)

        output_template = str(tmp / "{artist} - {title}.{output-ext}")

        if mode == "legacy":
            spotdl_args = [url,
                           "--output", output_template,
                           "--output-format", cfg.get("format", "mp3"),
                           "--download-threads", str(cfg.get("threads", 4))]
            if cfg.get("lyrics", True):
                spotdl_args += ["--lyrics-provider", "musixmatch"]
            if cfg.get("bitrate", "320k") != "320k":
                warn("This spotdl version does not expose bitrate control; using its default.")
            if not cfg.get("cover_art", True):
                warn("This spotdl version does not expose a no-cover flag; keeping default behavior.")
        else:
            spotdl_args = ["download", url,
                           "--output",  output_template,
                           "--format",  cfg.get("format", "mp3"),
                           "--bitrate", cfg.get("bitrate", "320k"),
                           "--threads", str(cfg.get("threads", 4)),
                           "--overwrite", "force",
                           "--simple-tui",
                           "--log-level", "ERROR"]
            if cfg.get("lyrics", True):
                spotdl_args += ["--lyrics", "musixmatch"]
            if not cfg.get("cover_art", True):
                spotdl_args.append("--no-cover")

        cmd = [spotdl, *spotdl_args]

        console.print()
        console.print(Panel(f"[{GRN}]$ {escape(' '.join(cmd))}[/]",
                            title=f"[bold {LGY}]spotdl engine[/]",
                            border_style=DGY, box=box.SIMPLE))
        console.print()

        t0     = time.time()
        try:
            result = _run_spotdl_with_progress(spotdl_args, stype)
            if result.stdout:
                sys.stdout.write(result.stdout)
                sys.stdout.flush()
            if result.stderr:
                sys.stderr.write(result.stderr)
                sys.stderr.flush()
            elapsed = time.time() - t0

            if result.returncode != 0:
                combined = f"{result.stdout}\n{result.stderr}".lower()
                if "rate/request limit" in combined or "retry will occur after" in combined:
                    warn("spotdl hit a rate limit. Wait for the cooldown to expire before retrying.")
                else:
                    err("spotdl exited with an error — see output above.")
                return
        except KeyboardInterrupt:
            warn("Download cancelled by user.")
            return
        except FileNotFoundError:
            err("spotdl executable not found. Your environment may be broken.")
            return

        audio_files = sorted(p for p in tmp.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXTS)
        if not audio_files:
            err("No audio files produced. Possibly a region/availability issue.")
            return

        ok(f"Downloaded {len(audio_files)} file(s) in {elapsed:.1f}s")
        console.print()

        moved: list[Path] = []
        for audio_file in audio_files:
            tags  = read_audio_tags(audio_file)
            genre = tags.get("genre")
            if _is_unknown_genre(genre):
                alt_genre = fetch_itunes_genre(
                    str(tags.get("title") or audio_file.stem),
                    str(tags.get("artist") or ""),
                )
                if alt_genre:
                    genre = alt_genre
                    tags["genre"] = alt_genre

            genre = genre or cfg.get("fallback_genre", "Unknown")
            dest_dir = (BASE_DIR / genre_folder(genre)) if cfg.get("auto_genre_folder",True) else BASE_DIR
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / audio_file.name
            if dest.exists() and not cfg.get("overwrite", False):
                ts   = datetime.now().strftime("%Y%m%d%H%M%S")
                dest = dest_dir / f"{dest.stem}_{ts}{dest.suffix}"
            shutil.move(str(audio_file), dest)
            moved.append(dest)
            show_track_card(tags, dest)

        cfg.setdefault("history", [])
        for d in moved:
            cfg["history"].insert(0, {"url":url,"file":str(d),
                                      "time":datetime.now().isoformat(timespec="seconds")})
        cfg["history"] = cfg["history"][:50]
        save_config(cfg)
        console.print(Rule(style=GRN))
        ok(f"Files saved under {BASE_DIR}")
        console.print()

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
#  Shell — readline + main loop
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
    shell()
