from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable

import requests
from mutagen import File as MutagenFile

CONFIG_DIR = Path.home() / ".spotifytomp3"
CONFIG_FILE = Path.home() / ".spotifytomp3.json"
HISTORY_F = CONFIG_DIR / "history.log"
MUSIC_DIR = Path.home() / "spotify_songs"

DEFAULT_CONFIG: dict = {
    "format": "mp3",
    "bitrate": "320k",
    "threads": 4,
    "overwrite": False,
    "lyrics": True,
    "cover_art": True,
    "auto_genre_folder": True,
    "fallback_genre": "Unknown",
    "history": [],
}

ALLOWED_FORMATS = {"mp3", "flac", "ogg"}
ALLOWED_BITRATES = {"128k", "192k", "256k", "320k"}

AUDIO_EXTS = {".mp3", ".flac", ".ogg", ".opus", ".m4a", ".mp4", ".aac", ".wav"}

GENRE_ICONS: dict[str, str] = {
    "pop":"🎵","rock":"🎸","hip-hop":"🎤","rap":"🎤","r&b":"🎶","soul":"🎶",
    "jazz":"🎷","blues":"🎷","classical":"🎻","electronic":"🎛️","dance":"🎛️",
    "edm":"🎛️","country":"🤠","folk":"🪕","metal":"⚡","punk":"⚡",
    "indie":"🌿","alternative":"🌿","latin":"🌴","reggae":"🌴",
    "k-pop":"✨","anime":"🌸","unknown":"🎧",
}

SPOTIFY_RE = re.compile(
    r"^https?://open\.spotify\.com/(track|album|playlist|artist)/([A-Za-z0-9]+)(?:[/?#].*)?$",
    re.IGNORECASE,
)
SPOTIPY_CLIENT_ID_ENV = "SPOTIPY_CLIENT_ID"
SPOTIPY_CLIENT_SECRET_ENV = "SPOTIPY_CLIENT_SECRET"
_TOKEN_CACHE: dict[str, object] = {"value": "", "expires_at": 0.0}

_SENTINEL = "SPOTIFYTOMP3_VENV_ACTIVE"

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


def validated_config(cfg: dict) -> dict:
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
                return validated_config({**DEFAULT_CONFIG, **json.load(f)})
        except Exception:
            pass
    return validated_config(DEFAULT_CONFIG)


def save_config(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(validated_config(cfg), f, indent=2)


def parse_spotify_url(url: str) -> Optional[tuple[str, str]]:
    m = SPOTIFY_RE.match(url.strip())
    return (m.group(1).lower(), m.group(2)) if m else None


def _norm_text(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _is_unknown_genre(genre: Optional[str]) -> bool:
    if genre is None:
        return True
    g = str(genre).strip().lower()
    return g in ("", "—", "-", "unknown", "none", "null", "n/a")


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


def duration_fmt(secs: Optional[int]) -> str:
    if secs is None:
        return "?"
    m, s = divmod(int(secs), 60)
    return f"{m}:{s:02d}"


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


def spotify_type_label(t: str) -> str:
    return {"track":"🎵 Track","album":"💿 Album",
            "playlist":"📋 Playlist","artist":"🎤 Artist"}.get(t, t.title())


def _spotify_env_hint() -> str:
    return (
        f"Set env vars {SPOTIPY_CLIENT_ID_ENV} and {SPOTIPY_CLIENT_SECRET_ENV} "
        f"to enable Spotify API metadata."
    )


def _genre_hint() -> str:
    return "Genre fallback source: iTunes Search API when Spotify has no artist genre."


def _clean_genre(raw: str) -> str:
    raw = raw.strip()
    if not raw or raw.lower() in ("", "none", "null"):
        return "Unknown"
    m = re.match(r"\((\d+)\)", raw)
    if m:
        idx = int(m.group(1))
        return _ID3V1[idx] if idx < len(_ID3V1) else "Unknown"
    return raw.split(";")[0].split("/")[0].strip() or "Unknown"


def read_audio_tags(path: Path) -> dict:
    info: dict = {k: None for k in ("title", "artist", "album", "year", "genre", "duration")}
    try:
        audio = MutagenFile(path)
        if not audio:
            return info
        tags = getattr(audio, "tags", None) or {}
        info["title"] = str(tags.get("TIT2", path.stem))
        info["artist"] = str(tags.get("TPE1", "Unknown"))
        info["album"] = str(tags.get("TALB", ""))
        info["year"] = str(tags.get("TDRC", ""))
        info["genre"] = _clean_genre(str(tags.get("TCON", "")))
        length = getattr(getattr(audio, "info", None), "length", None)
        if length is not None:
            info["duration"] = int(length)
    except Exception:
        pass
    return info


def genre_folder(genre: str) -> str:
    return re.sub(r'[<>:"/\\|?*]', "", genre).strip() or "Unknown"


def _human_size(b: int) -> str:
    for u in ("B", "KB", "MB", "GB"):
        if b < 1024:
            return f"{b:.1f} {u}"
        b //= 1024
    return f"{b:.1f} TB"


def _genre_icon(genre: str) -> str:
    g = genre.lower()
    for k, v in GENRE_ICONS.items():
        if k in g:
            return v
    return "🎧"


# ─── spotdl Engine ──────────────────────────────────────────────────────────────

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


def spotdl_mode(bin_path: str) -> str:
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


def download(
    url: str,
    cfg: dict,
    progress_cb: Optional[Callable[[str, int], None]] = None,
) -> tuple[list[dict], Optional[dict]]:
    cfg = validated_config(cfg)
    parsed = parse_spotify_url(url)
    if not parsed:
        raise ValueError("Invalid Spotify URL")
    stype, _ = parsed

    MUSIC_DIR.mkdir(parents=True, exist_ok=True)

    if progress_cb:
        progress_cb("Fetching metadata…", 0)
    display_info, _ = fetch_display_info(url, stype)

    with tempfile.TemporaryDirectory(prefix="s2mp3_dl_") as tmpdir:
        tmp = Path(tmpdir)
        spotdl = _spotdl_bin()
        mode = spotdl_mode(spotdl)

        output_template = str(tmp / "{artist} - {title}.{output-ext}")

        if mode == "legacy":
            spotdl_args = [
                url,
                "--output", output_template,
                "--output-format", cfg.get("format", "mp3"),
                "--download-threads", str(cfg.get("threads", 4)),
            ]
            if cfg.get("lyrics", True):
                spotdl_args += ["--lyrics-provider", "musixmatch"]
        else:
            spotdl_args = [
                "download", url,
                "--output", output_template,
                "--format", cfg.get("format", "mp3"),
                "--bitrate", cfg.get("bitrate", "320k"),
                "--threads", str(cfg.get("threads", 4)),
                "--overwrite", "force",
                "--simple-tui",
                "--log-level", "ERROR",
            ]
            if cfg.get("lyrics", True):
                spotdl_args += ["--lyrics", "musixmatch"]
            if not cfg.get("cover_art", True):
                spotdl_args.append("--no-cover")

        cmd = [spotdl, *spotdl_args]

        if progress_cb:
            progress_cb("Downloading…", 30)

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        except FileNotFoundError:
            raise RuntimeError("spotdl executable not found")
        except subprocess.TimeoutExpired:
            raise RuntimeError("Download timed out")

        if result.returncode != 0:
            combined = (result.stdout + "\n" + result.stderr).lower()
            if "rate" in combined or "retry" in combined:
                raise RuntimeError("Rate limited. Wait before retrying.")
            raise RuntimeError(result.stderr[:500] or "Download failed")

        if progress_cb:
            progress_cb("Processing files…", 70)

        audio_files = sorted(
            p for p in tmp.rglob("*")
            if p.is_file() and p.suffix.lower() in AUDIO_EXTS
        )
        if not audio_files:
            raise RuntimeError("No audio files produced")

        results: list[dict] = []
        for audio_file in audio_files:
            tags = read_audio_tags(audio_file)
            genre = tags.get("genre")
            if _is_unknown_genre(genre):
                alt = fetch_itunes_genre(
                    str(tags.get("title") or audio_file.stem),
                    str(tags.get("artist") or ""),
                )
                if alt:
                    genre = alt
                    tags["genre"] = alt

            genre = genre or cfg.get("fallback_genre", "Unknown")
            dest_dir = (
                MUSIC_DIR / genre_folder(genre)
                if cfg.get("auto_genre_folder", True)
                else MUSIC_DIR
            )
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / audio_file.name
            if dest.exists() and not cfg.get("overwrite", False):
                ts = datetime.now().strftime("%Y%m%d%H%M%S")
                dest = dest_dir / f"{dest.stem}_{ts}{dest.suffix}"
            shutil.move(str(audio_file), dest)
            results.append({"path": str(dest), "tags": {**tags, "genre": genre}})

        if progress_cb:
            progress_cb("Saving…", 100)

        cfg.setdefault("history", [])
        for r2 in results:
            cfg["history"].insert(
                0,
                {
                    "url": url,
                    "file": r2["path"],
                    "time": datetime.now().isoformat(timespec="seconds"),
                },
            )
        cfg["history"] = cfg["history"][:50]
        save_config(cfg)

        return results, display_info
