<p align="center"><img src="banner.png" alt="Santa Peek"></p>

<p align="center">
<img src="icon.png" width="96" alt=""><br>
Pixel-art Santa visits your desktop: peeks, walks, naps, flies his sleigh and blows kisses.<br>
Clicks pass straight through him, so you can keep working.
</p>

<p align="center"><img src="docs/demo.gif" alt="Santa walking, sleeping, flying and blowing a kiss over a desktop"></p>

## Install

**Windows (PowerShell)**

```powershell
irm https://raw.githubusercontent.com/deviengeorge/santa-peek/main/install.ps1 | iex
```

**Windows (cmd)**

```bat
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/deviengeorge/santa-peek/main/install.ps1 | iex"
```

**Linux** (Hyprland, Sway, KDE Plasma, and Ubuntu/GNOME through XWayland)

```sh
curl -fsSL https://raw.githubusercontent.com/deviengeorge/santa-peek/main/install.sh | sh
```

On Windows, if Python with PySide6 and pycairo is already installed, only Santa's source is downloaded. Otherwise you get the 40 MB exe.

The Windows exe is not code-signed, so SmartScreen may warn if you download it by hand.

## Settings

<p align="center"><img src="docs/settings.png" width="600" alt="Settings window"></p>

- Switch each animation, the sound, lights and snow on or off
- Play the full show or one random animation
- Set how often he visits
- ▶ tries one animation right away

## From a terminal

```sh
./santa.py full      # every enabled animation
./santa.py random    # just one
./santa.py sleigh    # by name: look watch present gifts dance wink hop walk sleep sleigh kiss
```

On Windows: `SantaPeek.exe play sleigh`.

Following your mouse works on Windows and Hyprland. GNOME support is new and not yet tested on a real Ubuntu desktop.

## Uninstall

Turn the timer off in the settings first. Then:

- Windows: delete `%LOCALAPPDATA%\SantaPeek` and the Start menu shortcut.
- Linux: delete `~/.local/share/santa-peek` and `~/.local/share/applications/santa-peek.desktop`.

## License

MIT
