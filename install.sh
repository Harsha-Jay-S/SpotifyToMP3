#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
#  SpotifyToMP3 v3.0 — Installer
#  Usage: bash install.sh
#
#  NOTE: This installer only places the script on your PATH.
#        ALL Python packages (rich, spotdl, mutagen, requests) are installed
#        into a temporary venv each time you run `spotifytomp3`, then wiped
#        on exit.  Nothing is permanently installed on your system.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

G='\033[38;2;29;185;84m'; W='\033[1;37m'; D='\033[38;2;83;83;83m'
R='\033[38;2;233;20;41m'; Z='\033[0m'

info() { echo -e "  ${G}●${Z}  $*"; }
ok()   { echo -e "  ${G}✔${Z}  ${W}$*${Z}"; }
err()  { echo -e "  ${R}✖${Z}  $*" >&2; exit 1; }
sep()  { echo -e "${G}──────────────────────────────────────────────────────────${Z}"; }

echo
echo -e "${G}"
cat << 'BANNER'
   ██████╗ ██████╗  ██████╗ ████████╗██╗███████╗██╗   ██╗
  ██╔════╝ ██╔══██╗██╔═══██╗╚══██╔══╝██║██╔════╝╚██╗ ██╔╝
  ╚█████╗  ██████╔╝██║   ██║   ██║   ██║█████╗   ╚████╔╝ 
   ╚═══██╗ ██╔═══╝ ██║   ██║   ██║   ██║██╔══╝    ╚██╔╝  
  ██████╔╝ ██║     ╚██████╔╝   ██║   ██║██║        ██║   
  ╚═════╝  ╚═╝      ╚═════╝    ╚═╝   ╚═╝╚═╝        ╚═╝   
      Installer v3.0  —  ephemeral venv edition
BANNER
echo -e "${Z}"
sep

# ── Python check ──────────────────────────────────────────────────────────────
info "Checking Python 3 …"
PYTHON=$(command -v python3 || command -v python || true)
[[ -z "$PYTHON" ]] && err "Python 3 is required but not found."
PY_VER=$("$PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
[[ "${PY_VER%%.*}" -lt 3 ]] && err "Python 3.8+ required (found $PY_VER)"
ok "Found Python $PY_VER"

# ── venv module check ─────────────────────────────────────────────────────────
info "Checking python3-venv …"
if ! "$PYTHON" -m venv --help &>/dev/null; then
    echo -e "  ${R}✖${Z}  python3-venv not found."
    echo -e "  Attempting to install python3-venv for your distro..."
    if command -v apt-get &>/dev/null; then
        sudo apt-get update -y && sudo apt-get install -y python3-venv -q
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y python3
    elif command -v pacman &>/dev/null; then
        sudo pacman -Sy --noconfirm python
    elif command -v zypper &>/dev/null; then
        sudo zypper install -y python3
    elif command -v brew &>/dev/null; then
        brew install python
    elif command -v apk &>/dev/null; then
        sudo apk add python3
    else
        err "Install python3-venv for your distro manually, then re-run this installer."
    fi
    # Recheck
    if ! "$PYTHON" -m venv --help &>/dev/null; then
        err "Failed to install venv module automatically. Please install it manually."
    fi
fi
ok "python3-venv available"

# ── Locate the script ─────────────────────────────────────────────────────────
SCRIPT_SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/spotifytomp3.py"
[[ ! -f "$SCRIPT_SRC" ]] && err "spotifytomp3.py not found next to install.sh"

# ── Choose install dir ────────────────────────────────────────────────────────
INSTALL_DIR="$HOME/.local/bin"
for d in "$HOME/.local/bin" "$HOME/bin"; do
    if echo "$PATH" | grep -q "$d"; then INSTALL_DIR="$d"; break; fi
done
mkdir -p "$INSTALL_DIR"

DEST="$INSTALL_DIR/spotifytomp3"
info "Installing → $DEST"
cp "$SCRIPT_SRC" "$DEST"
chmod +x "$DEST"
ok "Installed to $DEST"

# ── PATH auto-fix ─────────────────────────────────────────────────────────────
if ! command -v spotifytomp3 &>/dev/null; then
    for RC in "$HOME/.bashrc" "$HOME/.zshrc" "$HOME/.profile"; do
        if [[ -f "$RC" ]] && ! grep -q '\.local/bin' "$RC" 2>/dev/null; then
            echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$RC"
            ok "Added PATH to $RC"
        fi
    done
    echo
    echo -e "  ${W}Run once to activate PATH in current shell:${Z}"
    echo -e "    ${G}source ~/.bashrc${Z}   (or ~/.zshrc)"
fi

# ── Library folder ────────────────────────────────────────────────────────────
mkdir -p "$HOME/spotify_songs"
ok "Library folder: $HOME/spotify_songs"

sep
echo
echo -e "  ${G}✔  SpotifyToMP3 v3.0 installed!${Z}"
echo
echo -e "  ${W}Run:${Z}  ${G}spotifytomp3${Z}"
echo
echo -e "  ${D}On first launch, a temporary venv is created in /tmp,${Z}"
echo -e "  ${D}packages are installed, the shell runs, and on exit${Z}"
echo -e "  ${D}the entire venv is automatically wiped. No clutter.${Z}"
echo
sep
echo
