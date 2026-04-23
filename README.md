# SpotifyToMP3 🎵

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python Version](https://img.shields.io/badge/python-3.8%2B-blue)
![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey)

> **Stream Less · Own More · Vibe Always**

SpotifyToMP3 is an interactive command-line application that allows you to download your favorite Spotify tracks, albums, and playlists as MP3s directly to your computer.

## 🚀 The "Ephemeral Venv" Architecture

Unlike typical Python applications, **SpotifyToMP3 does not pollute your system**.
When you run the tool:
1. It automatically builds a temporary, isolated Python virtual environment (`venv`) in your system's temp folder.
2. It installs all heavy dependencies (`rich`, `spotdl`, `mutagen`, `requests`) inside that temp folder.
3. It launches the interactive shell.
4. **On exit (or crash), it completely wipes the temp folder.**

Zero leftover packages. Zero system clutter. Just your MP3 files saved beautifully in `~/spotify_songs`.

## 📦 Installation

**On Linux / macOS:**
```bash
bash install.sh
```
*Note: Make sure to restart your terminal or `source ~/.bashrc` if `~/.local/bin` was just added to your PATH.*

**On Windows:**
```powershell
.\install.ps1
```
*Note: This will install a wrapper to `~\.local\bin` and add it to your PATH.*

## 🎧 Usage

Once installed, simply run the tool from anywhere:
```bash
spotifytomp3
```

### Available Commands
Inside the interactive shell, you can use:

| Command | Description | Example |
|---|---|---|
| `download <url>` | Download a track/album/playlist | `download https://open.spotify.com/track/...` |
| `info <url>` | Fetch metadata without downloading | `info https://open.spotify.com/album/...` |
| `library` | Browse downloaded music | `library` |
| `search <query>` | Search Spotify for tracks | `search billie eilish` |
| `settings` | View current configuration | `settings` |
| `history` | Show your last 50 downloads | `history` |
| `venv` | Show the ephemeral venv status | `venv` |

## ⚙️ Configuration

By default, downloads are sorted into genre subfolders inside `~/spotify_songs`. You can adjust settings dynamically inside the shell. For example:
- `settings set bitrate 320k`
- `settings set format flac`
- `settings set auto_genre_folder false`

## 🛠 Dependencies
If you're curious, here is what the tool downloads dynamically during its ephemeral session:
- `spotdl` (The core download engine)
- `mutagen` (For ID3 tags)
- `rich` (For the beautiful terminal UI)
- `requests` (For querying Spotify oEmbed data)

**FFmpeg:** `spotdl` requires FFmpeg for audio transcoding. SpotifyToMP3 will attempt to auto-download a local copy of FFmpeg into your `~/.spotdl` directory if you don't already have it installed system-wide.

## 📄 License
This project is licensed under the MIT License.
