#!/bin/sh
# Installs Santa Peek for the current user. No root needed.
set -eu
dir="${XDG_DATA_HOME:-$HOME/.local/share}/santa-peek"

missing=""
python3 -c 'import cairo, gi; gi.require_version("Gtk", "3.0"); gi.require_version("GtkLayerShell", "0.1")' 2>/dev/null ||
    missing="python-gobject python-cairo gtk3 gtk-layer-shell"
command -v pw-play >/dev/null || missing="$missing pipewire"
if [ -n "$missing" ]; then
    echo "Install these first, then run this again:"
    echo "  Arch:   pacman -S python-gobject python-cairo gtk3 gtk-layer-shell pipewire"
    echo "  Fedora: dnf install python3-gobject python3-cairo gtk3 gtk-layer-shell pipewire-utils"
    echo "  Ubuntu: apt install python3-gi python3-gi-cairo gir1.2-gtklayershell-0.1 pipewire-bin"
    exit 1
fi

mkdir -p "$dir"
curl -fsSL https://github.com/deviengeorge/santa-peek/archive/refs/heads/main.tar.gz |
    tar -xz --strip-components=1 -C "$dir"
"$dir/gui.py" --install
echo "Santa Peek installed. Open it from your app launcher, or run: $dir/gui.py"
