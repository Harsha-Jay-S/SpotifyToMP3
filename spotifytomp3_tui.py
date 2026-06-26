#!/usr/bin/env python3
# ─────────────────────────────────────────────────────────────────────────────
#  SpotifyToMP3 TUI  ·  v3.0.0
#  OpenCode-inspired terminal UI · Spotify-themed · Textual engine
# ─────────────────────────────────────────────────────────────────────────────
#  Architecture:
#    App (SpotifyToMP3App)
#    ├── Horizontal
#    │   ├── Sidebar (persistent nav)
#    │   └── ContentSwitcher (swaps panels below)
#    │       ├── HomePanel          dashboard
#    │       ├── LibraryPanel       browse tracks by genre
#    │       ├── SearchPanel        search Spotify API
#    │       ├── DownloadPanel      URL entry + progress
#    │       ├── SettingsPanel      config editor
#    │       └── HistoryPanel       recent downloads
#    └── StatsBar (persistent footer)
# ─────────────────────────────────────────────────────────────────────────────

from __future__ import annotations

import os, re, json, subprocess, shutil, tempfile, time, base64, threading
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from mutagen import File as MutagenFile

# ─── Constants & Palette ──────────────────────────────────────────────────────
VERSION       = "3.0.0"
BASE_DIR      = Path.home() / "spotify_songs"
CONFIG_FILE   = Path.home() / ".spotifytomp3.json"
GRN = "#1DB954"
WHT = "#FFFFFF"
LGY = "#B3B3B3"
DGY = "#535353"
YLW = "#F59B23"
RED = "#E91429"
CYN = "#56B4D3"


from core import (
    load_config, save_config, parse_spotify_url, spotify_credentials,
    fetch_display_info,
    fetch_spotify_search_tracks, read_audio_tags,
    duration_fmt, _human_size, _genre_icon,
    download,
    DEFAULT_CONFIG, ALLOWED_FORMATS, ALLOWED_BITRATES, AUDIO_EXTS,
    SPOTIPY_CLIENT_ID_ENV, SPOTIPY_CLIENT_SECRET_ENV,
)

# TUI-compatible wrappers for core functions
load_cfg = load_config
save_cfg = save_config
parse_url = parse_spotify_url
fetch_info = fetch_display_info
read_tags = read_audio_tags
_gicon = _genre_icon
_hsize = _human_size
_creds = spotify_credentials
_CID = SPOTIPY_CLIENT_ID_ENV
_CS = SPOTIPY_CLIENT_SECRET_ENV

def _dur(ms: int | None) -> str:
    return duration_fmt((ms or 0) // 1000)

def search_spotify(q: str) -> list[dict]:
    return fetch_spotify_search_tracks(q, limit=10)

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.command import Hit, Provider
from textual.containers import Container, Horizontal, ScrollableContainer
from textual.reactive import reactive
from textual.theme import Theme
from textual.widget import Widget
from textual.widgets import (
    DataTable, Input, Static, ContentSwitcher,
)


# ─── Theme ─────────────────────────────────────────────────────────────────────
SPOTIFY_THEME = Theme(
    name="spotify", primary=GRN, secondary=CYN, accent=GRN,
    background="#121212", surface="#1A1A1A",
    foreground=WHT, error=RED, success=GRN, warning=YLW,
    boost="#282828", dark=True,
)

# ─── Stats Bar ────────────────────────────────────────────────────────────────
class StatsBar(Widget):
    track_c = reactive(0)
    genre_c = reactive(0)
    status  = reactive("Ready")

    def render(self):
        cols, _ = os.get_terminal_size()
        left = f"[{GRN}]◉[/]  [bold {WHT}]{self.track_c}[/][{LGY}] tracks [/][{DGY}]·[/]  [bold {WHT}]{self.genre_c}[/][{LGY}] genres [/][{DGY}]·[/]  [{LGY}]{self.status}[/]"
        right = f"[{DGY}]Ctrl+P[/] [{LGY}]palette[/]  [{DGY}]F1-F5[/] [{LGY}]nav[/]  [{DGY}]q[/] [{LGY}]quit[/]  [bold {GRN}]v{VERSION}[/]"
        pad = max(0, cols - len(left) - len(right) + 40)
        return f"{left}{' '*pad}{right}"


# ─── Sidebar ──────────────────────────────────────────────────────────────────
class SidebarItem(Widget):
    def __init__(self, label, icon, sid, shortcut=""):
        super().__init__()
        self._label = label; self._icon = icon; self._sid = sid; self._shortcut = shortcut
        self.active = False

    def render(self):
        ind = "▌" if self.active else " "
        st = f"bold {GRN}" if self.active else LGY
        sc = f"  [{DGY}]{self._shortcut}[/]" if self._shortcut else ""
        return f" {ind} [{st}]{self._icon}  {self._label}[/{st}]{sc}"


class Sidebar(Widget):
    def compose(self):
        yield Static("[bold #1DB954]◉ SpotifyToMP3[/]", id="sbt")
        yield Static(f"[{DGY}]v{VERSION}[/]", id="sbv")
        yield Static("", classes="sep")
        self.items = []
        for l, i, s, sc in [("Home","🏠","home",""),("Library","🗂","library","F1"),
                            ("Search","🔍","search","F2"),("Download","⬇","download","F3"),
                            ("Settings","⚙","settings","F4"),("History","🕑","history","F5")]:
            it = SidebarItem(l,i,s,sc)
            self.items.append(it)
            yield it

    def set_active(self, sid):
        for it in self.items:
            it.active = (it._sid == sid)
        self.refresh()


# ─── Command Provider ─────────────────────────────────────────────────────────
class CmdProv(Provider):
    async def search(self, q):
        for t, d, a in [("Home","Dashboard","home"),("Library","Browse tracks","library"),
                        ("Search","Search Spotify","search"),("Download","Download URL","download"),
                        ("Settings","Configuration","settings"),("History","Download log","history"),
                        ("Toggle Theme","Dark/Light","toggle_theme"),("Quit","Exit","quit")]:
            if q.lower() in t.lower() or q.lower() in d.lower():
                yield Hit(len(q), f"[bold {GRN}]{t}[/]", lambda a=a: self.app.action_switch(a), d)

# ─── Home Panel ──────────────────────────────────────────────────────────────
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

class HomePanel(Widget):
    def compose(self):
        yield Static(BANNER, id="logo")
        yield Static(f"[bold {GRN}]⋆  Stream Less · Own More · Vibe Always  ⋆[/]", id="tag")
        yield Static("", classes="sep")
        yield Static(
            f"[{LGY}]  Ready at [/][{WHT}]{BASE_DIR}[/]\n"
            f"[{LGY}]  Navigate with sidebar or F1-F5.  "
            f"[{DGY}]Ctrl+P for command palette.[/]"
        )

    def on_mount(self):
        app = self.app
        if not isinstance(app, App): return
        if BASE_DIR.exists():
            app.stats_bar.track_c = sum(1 for _ in BASE_DIR.rglob("*") if _.suffix.lower() in AUDIO_EXTS)
            app.stats_bar.genre_c = len([d for d in BASE_DIR.iterdir() if d.is_dir()])


# ─── Library Panel ────────────────────────────────────────────────────────────
class LibraryPanel(Widget):
    def compose(self):
        yield Static("[bold #1DB954]🗂  Your Music Library[/]", id="sct")
        yield Static("", classes="sep")
        yield ScrollableContainer(id="libc")

    def on_mount(self):
        self._refresh()

    def _refresh(self):
        c = self.query_one("#libc", ScrollableContainer)
        c.remove_children()
        if not BASE_DIR.exists() or not any(BASE_DIR.iterdir()):
            c.mount(Static(f"  [{LGY}]Library is empty. Download something first! 🎵[/]"))
            self._upd_stats(0,0); return

        genres = sorted((d for d in BASE_DIR.iterdir() if d.is_dir()), key=lambda d: d.name.lower())
        root_f = sorted(p for p in BASE_DIR.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS)
        total = 0

        for gd in genres:
            files = sorted(p for p in gd.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS)
            if not files: continue
            total += len(files)
            c.mount(Static(f"\n  {_gicon(gd.name)}  [bold {WHT}]{gd.name}[/]  [{DGY}]({len(files)} tracks)[/]"))
            tb = DataTable(border_style=DGY)
            tb.add_column("#",width=4); tb.add_column("Title",width=40)
            tb.add_column("Artist",width=25); tb.add_column("Album",width=25)
            tb.add_column("Dur",width=7); tb.add_column("Size",width=8)
            for i,f in enumerate(files,1):
                tg = read_tags(f); s = f.stat().st_size
                tb.add_row(str(i),str(tg.get("title") or f.stem),str(tg.get("artist","—")),
                           str(tg.get("album","—")), _dur(tg.get("duration")), _hsize(s))
            c.mount(tb)

        if root_f:
            total += len(root_f)
            c.mount(Static(f"\n  🎧  [bold {WHT}](uncategorized)[/]  [{DGY}]({len(root_f)} tracks)[/]"))
            tb = DataTable(border_style=DGY)
            tb.add_column("#",width=4); tb.add_column("Title",width=40)
            tb.add_column("Artist",width=25); tb.add_column("Album",width=25)
            tb.add_column("Dur",width=7); tb.add_column("Size",width=8)
            for i,f in enumerate(root_f,1):
                tg = read_tags(f); s = f.stat().st_size
                tb.add_row(str(i),str(tg.get("title") or f.stem),str(tg.get("artist","—")),
                           str(tg.get("album","—")), _dur(tg.get("duration")), _hsize(s))
            c.mount(tb)

        if not total: c.mount(Static(f"  [{LGY}]No audio files found.[/]"))
        self._upd_stats(total, len(genres) + (1 if root_f else 0))

    def _upd_stats(self, tracks, genres):
        app = self.app
        if isinstance(app, App):
            app.stats_bar.track_c = tracks
            app.stats_bar.genre_c = genres


# ─── Search Panel ─────────────────────────────────────────────────────────────
class SearchPanel(Widget):
    def compose(self):
        yield Static("[bold #1DB954]🔍  Search Spotify[/]", id="sct")
        yield Static("", classes="sep")
        yield Input(placeholder="Search for tracks… (e.g. 'billie eilish bad guy')", id="si")
        yield ScrollableContainer(id="sr")

    def on_mount(self):
        self.query_one("#si", Input).focus()

    def on_input_submitted(self, e):
        if e.input.id == "si" and e.value.strip():
            self._go(e.value.strip())

    @work(thread=True)
    def _go(self, q):
        app = self.app
        if isinstance(app, App): app.stats_bar.status = f"Searching: {q}…"
        tracks = search_spotify(q)
        self.call_from_thread(self._show, tracks, q)

    def _show(self, tracks, q):
        c = self.query_one("#sr", ScrollableContainer)
        c.remove_children()
        app = self.app
        if not tracks:
            c.mount(Static(f"  [{YLW}]No results for '{q}'[/]"))
            if isinstance(app, App): app.stats_bar.status = "No results"
            return
        if not _creds():
            c.mount(Static(f"  [{YLW}]Set {_CID} and {_CS} env vars for search[/]"))
            if isinstance(app, App): app.stats_bar.status = "API credentials missing"
            return
        c.mount(Static(f"\n  [bold {WHT}]Results for '{q}'[/]  [{DGY}]({len(tracks)} found)[/]\n"))
        tb = DataTable(border_style=GRN)
        tb.add_column("#",width=4); tb.add_column("Title",width=35); tb.add_column("Artist",width=25)
        tb.add_column("Album",width=25); tb.add_column("Dur",width=7); tb.add_column("URL",width=45)
        for i,tr in enumerate(tracks,1):
            tb.add_row(str(i),str(tr.get("title","—")),str(tr.get("artist","—")),
                       str(tr.get("album","—")),str(tr.get("duration","—")),str(tr.get("spotify_url","")))
        c.mount(tb)
        c.mount(Static(f"\n  [{LGY}]Copy a URL, then use Download panel to fetch it.[/]"))
        if isinstance(app, App): app.stats_bar.status = f"Found {len(tracks)} tracks"


# ─── Download Panel ──────────────────────────────────────────────────────────
class DownloadPanel(Widget):
    def compose(self):
        yield Static("[bold #1DB954]⬇  Download[/]", id="sct")
        yield Static("", classes="sep")
        yield Input(placeholder="Spotify URL (track/album/playlist)…", id="dui")
        yield Static("", id="dip")
        yield Static("", id="dprog")
        yield ScrollableContainer(id="dres")

    def on_mount(self):
        self.query_one("#dui", Input).focus()

    def on_input_submitted(self, e):
        if e.input.id == "dui" and e.value.strip():
            self._start(e.value.strip())

    def _pcb(self, status, pct):
        self.call_from_thread(self._up_prog, status, pct)

    def _up_prog(self, status, pct):
        app = self.app
        if isinstance(app, App): app.stats_bar.status = status
        bar = f"[{GRN}]{'█'*int(40*pct/100)}{'░'*(40 - int(40*pct/100))}[/]"
        self.query_one("#dprog", Static).update(f"  {bar}  [{LGY}]{pct}%[/]  [{WHT}]{status}[/]")

    @work(thread=True)
    def _start(self, url):
        app = self.app
        p = parse_url(url)
        if not p:
            self.call_from_thread(self._err, "Invalid Spotify URL")
            return
        stype = p[0]
        if isinstance(app, App): app.stats_bar.status = "Fetching metadata…"
        self.call_from_thread(self._meta, f"Fetching {stype} metadata…")
        info, _ = fetch_info(url)
        if info:
            self.call_from_thread(self._show_meta, info, stype)
        cfg = load_cfg()
        try:
            results, meta = download(url, cfg, self._pcb)
            self.call_from_thread(self._done, results, meta)
        except Exception as e:
            self.call_from_thread(self._err, str(e))

    def _meta(self, m):
        self.query_one("#dip", Static).update(f"  [{CYN}]{m}[/]")
    def _show_meta(self, d, st):
        lines = [f"\n  [bold {GRN}]📋  {st.upper()}[/]",
            f"  [{LGY}]Title: [/][bold {WHT}]{d.get('title','—')}[/]",
            f"  [{LGY}]Artist:[/] {d.get('artist','—')}",
            f"  [{LGY}]Album: [/]{d.get('album','—')}",
            f"  [{LGY}]Genre: [/]{d.get('genre','—')}"]
        self.query_one("#dip", Static).update("\n".join(lines))
    def _err(self, m):
        self.query_one("#dprog", Static).update("")
        self.query_one("#dres", ScrollableContainer).remove_children()
        self.query_one("#dres", ScrollableContainer).mount(Static(f"  [bold {RED}]✖  {m}[/]"))
        if isinstance(self.app, App): self.app.stats_bar.status = "Download failed"
    def _done(self, results, meta):
        self.query_one("#dprog", Static).update("")
        c = self.query_one("#dres", ScrollableContainer)
        c.remove_children()
        lines = [f"\n  [bold {GRN}]✔  Download Complete!  ({len(results)} files)[/]"]
        for r in results[:5]:
            tg = r.get("tags",{}); ic = _gicon(str(tg.get("genre","")))
            lines.append(f"  {ic}  [{WHT}]{tg.get('title','?')}[/] [{LGY}]by {tg.get('artist','?')}[/]")
        if len(results) > 5:
            lines.append(f"  [{DGY}]… and {len(results)-5} more[/]")
        lines.append(f"\n  [{DGY}]Saved to: {BASE_DIR}[/]")
        c.mount(Static("\n".join(lines)))
        app = self.app
        if isinstance(app, App):
            app.stats_bar.status = f"Downloaded {len(results)} tracks"
            app.stats_bar.track_c += len(results)


# ─── Settings Panel ───────────────────────────────────────────────────────────
class SettingsPanel(Widget):
    _DESC = {"format":"Output format","bitrate":"MP3 bitrate","threads":"Parallel threads",
             "overwrite":"Overwrite existing","lyrics":"Embed lyrics","cover_art":"Embed cover art",
             "auto_genre_folder":"Genre folders","fallback_genre":"Fallback genre"}

    def compose(self):
        yield Static("[bold #1DB954]⚙  Settings[/]", id="sct")
        yield Static("", classes="sep")
        yield ScrollableContainer(id="setc")

    def on_mount(self):
        self._ref()

    def _ref(self):
        c = self.query_one("#setc", ScrollableContainer)
        c.remove_children()
        cfg = load_cfg()
        tb = DataTable(border_style=GRN)
        tb.add_column("Setting",width=22); tb.add_column("Value",width=18)
        tb.add_column("Description",width=40); tb.add_column("Action",width=15)
        for k in DEFAULT_CONFIG:
            if k == "history": continue
            tb.add_row(f"[bold {WHT}]{k}[/]",f"[{GRN}]{cfg[k]}[/]",
                       f"[{LGY}]{self._DESC.get(k,'')}[/]","[{CYN}]click[/]")
        c.mount(tb)
        c.mount(Static(f"\n  [{LGY}]Click a row to toggle/edit the setting.[/]"))

    def on_data_table_row_selected(self, e):
        k = str(e.row.get_value(e.data_table.columns[0].key))
        self._edit(k)

    @work(thread=True)
    def _edit(self, k):
        cfg = load_cfg()
        o = DEFAULT_CONFIG.get(k)
        if o is None: return
        if isinstance(o, bool):
            cfg[k] = not cfg.get(k, o)
            save_cfg(cfg)
            self.call_from_thread(self._notif, k, str(cfg[k]))
        elif isinstance(o, int):
            cfg[k] = max(1, (cfg.get(k, o) or 1) + 1)
            save_cfg(cfg)
            self.call_from_thread(self._notif, k, str(cfg[k]))
        elif k == "format":
            fmts = list(ALLOWED_FORMATS)
            cur = str(cfg.get(k,"mp3"))
            cfg[k] = fmts[(fmts.index(cur)+1)%len(fmts)] if cur in fmts else fmts[0]
            save_cfg(cfg)
            self.call_from_thread(self._notif, k, cfg[k])
        elif k == "bitrate":
            brs = list(ALLOWED_BITRATES)
            cur = str(cfg.get(k,"320k"))
            cfg[k] = brs[(brs.index(cur)+1)%len(brs)] if cur in brs else brs[0]
            save_cfg(cfg)
            self.call_from_thread(self._notif, k, cfg[k])
        else:
            self.call_from_thread(self.app.notify, f"Edit {k} in {CONFIG_FILE}", severity="warning")

    def _notif(self, k, v):
        self.app.notify(f"{k} → {v}", severity="information")
        self._ref()


# ─── History Panel ────────────────────────────────────────────────────────────
class HistoryPanel(Widget):
    def compose(self):
        yield Static("[bold #1DB954]🕑  Download History[/]", id="sct")
        yield Static("", classes="sep")
        yield ScrollableContainer(id="histc")

    def on_mount(self):
        self._ref()

    def _ref(self):
        c = self.query_one("#histc", ScrollableContainer)
        c.remove_children()
        cfg = load_cfg()
        h = cfg.get("history",[])
        if not h:
            c.mount(Static(f"  [{LGY}]No download history yet. Go download something! 🎵[/]"))
            return
        c.mount(Static(f"\n  [bold {WHT}]Recent Downloads[/]  [{DGY}]({len(h)} total)[/]\n"))
        tb = DataTable(border_style=GRN)
        tb.add_column("#",width=4); tb.add_column("Time",width=20)
        tb.add_column("File",width=50); tb.add_column("URL",width=45)
        for i,e in enumerate(h[:20],1):
            tb.add_row(str(i),str(e.get("time","?")),str(Path(e.get("file","")).name),str(e.get("url","")))
        c.mount(tb)


# ─── Main App ─────────────────────────────────────────────────────────────────
class SpotifyToMP3App(App):
    CSS = """
    Screen { background: #121212; }
    #app-root { width: 100%; height: 100%; }
    #app-main { width: 100%; height: 100%; }
    Horizontal { width: 100%; height: 100%; }
    ContentSwitcher { width: 100%; height: 100%; padding: 1 2; }
    #sct { text-style: bold; padding: 0 0 1 0; border-bottom: solid #1DB954; margin: 0 0 1 0; }
    .sep { height: 0; border-bottom: dashed #282828; margin: 0 0 1 0; }
    #sidebar { width: 22; height: 100%; background: #1A1A1A; border-right: solid #282828; padding: 1; }
    #sbt { padding: 1 0; text-align: center; text-style: bold; }
    #sbv { text-align: center; padding: 0 0 1 0; }
    SidebarItem { padding: 1 0; height: 3; }
    SidebarItem:hover { background: #282828; }
    StatsBar { height: 1; background: #0A0A0A; color: #B3B3B3; padding: 0 2; }
    DataTable { margin: 0 0 1 0; }
    DataTable > .datatable--header { background: #1DB954; color: #121212; text-style: bold; }
    DataTable > .datatable--highlight { background: #282828; }
    Input { border: solid #1DB954; background: #1A1A1A; color: #FFFFFF; margin: 0 0 1 0; }
    Input:focus { border: solid #1DB954; }
    Static#logo { text-style: bold; color: #1DB954; }
    Static#tag { text-align: center; padding: 0 0 1 0; }
    Static#dip { margin: 0 0 1 0; border: solid #282828; padding: 0 1; }
    Static#dprog { margin: 0 0 1 0; }
    ScrollableContainer { width: 100%; }
    """

    BINDINGS = [
        Binding("q","quit","Quit"),
        Binding("f1","switch('library')","Library"),
        Binding("f2","switch('search')","Search"),
        Binding("f3","switch('download')","Download"),
        Binding("f4","switch('settings')","Settings"),
        Binding("f5","switch('history')","History"),
        Binding("ctrl+p","command_palette","Palette"),
    ]
    COMMANDS = {CmdProv}
    ENABLE_COMMAND_PALETTE = True

    def __init__(self):
        super().__init__()
        self.stats_bar = StatsBar()

    def compose(self):
        sw = ContentSwitcher(
            HomePanel(id="home"), LibraryPanel(id="library"),
            SearchPanel(id="search"), DownloadPanel(id="download"),
            SettingsPanel(id="settings"), HistoryPanel(id="history"),
        )
        yield Container(
            Horizontal(Sidebar(), sw, id="app-main"),
            self.stats_bar, id="app-root",
        )

    def on_mount(self):
        self.register_theme(SPOTIFY_THEME)
        self.theme = "spotify"
        sw = self.query_one(ContentSwitcher)
        sw.current = "home"
        self.stats_bar.styles.height = 1

    def action_switch(self, sid):
        sw = self.query_one(ContentSwitcher)
        if sid in [c.id for c in sw.children]:
            sw.current = sid
        try:
            self.query_one(Sidebar).set_active(sid)
        except: pass
        if sid == "library":
            try:
                p = sw.query_one("#library", LibraryPanel)
                p._refresh()
            except: pass

    def action_quit(self):
        self.exit(0)

    def action_toggle_theme(self):
        if self.theme == "spotify":
            self.theme = "default"
            self.notify("Light theme", severity="information")
        else:
            self.theme = "spotify"
            self.notify("Dark theme", severity="information")


# ─── Entry Point ──────────────────────────────────────────────────────────────
def run_tui():
    app = SpotifyToMP3App()
    app.run()


if __name__ == "__main__":
    run_tui()
