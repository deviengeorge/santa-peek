#!/usr/bin/env python3
"""Santa Peek settings window.

./gui.py              open the window
./gui.py --install    add the launcher entry and icon
"""
import os
import shutil
import subprocess
import sys

import cairo

import santa

HERE = os.path.dirname(os.path.abspath(__file__))
ICON = os.path.join(HERE, "icon.png")
BANNER = os.path.join(HERE, "banner.png")
EMOJI = {"look": "👀", "watch": "🖱️", "present": "🎁", "gifts": "🎉", "dance": "💃", "wink": "😉",
         "hop": "🐇", "walk": "🚶", "sleep": "😴", "sleigh": "🛷", "kiss": "😘"}
CSS = b"""
window { background: #11162a; color: #eef1fb; }
.card { background: #1b2240; border: 1px solid #2c3561; border-radius: 14px; padding: 14px 16px; }
.heading { color: #ffd140; font-weight: bold; font-size: 15px; }
.muted { color: #9aa3c7; }
.tile { background: #232b4f; border-radius: 10px; padding: 7px 10px; }
.tile:hover { background: #2b345e; }
button, spinbutton, spinbutton entry { background-image: none; background-color: #2f396b; color: #eef1fb;
  border: none; box-shadow: none; text-shadow: none; }
button { border-radius: 9px; padding: 6px 14px; }
button:hover { background-color: #3b4785; }
button.try { padding: 2px 9px; min-height: 22px; color: #ffd140; }
spinbutton { border-radius: 9px; }
.segment button:checked { background-color: #1f8c48; font-weight: bold; }
button.play { background-color: #d81b27; font-weight: bold; padding: 9px 26px; }
button.play:hover { background-color: #f0303c; }
button.save { padding: 9px 22px; }
button.close { padding: 2px 10px; font-weight: bold; }
button.close:hover { background-color: #d81b27; }
switch { background-image: none; background-color: #3a4270; border: none; border-radius: 14px; }
switch:checked { background-color: #1f8c48; }
switch slider { background-image: none; background-color: #ffffff; border: none; border-radius: 12px;
  box-shadow: none; min-width: 20px; min-height: 20px; }
"""
DESCRIPTION = "Pixel-art Santa visits your desktop: peeks, walks, naps, flies his sleigh and blows kisses."
DATA = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
UNITS = os.path.expanduser("~/.config/systemd/user")


def upscale(art, factor, path):
    big = cairo.ImageSurface(cairo.FORMAT_ARGB32, art.get_width() * factor, art.get_height() * factor)
    c = cairo.Context(big)
    c.scale(factor, factor)
    c.set_source_surface(art, 0, 0)
    c.get_source().set_filter(cairo.FILTER_NEAREST)
    c.paint()
    big.write_to_png(path)


def draw_images():
    icon, c = santa.canvas(128, 128)
    santa.oval(c, santa.INK, 64, 64, 63, 63)
    santa.oval(c, (0.10, 0.16, 0.34), 64, 64, 60, 60)
    c.arc(64, 64, 60, 0, 6.2832)
    c.clip()
    santa.stamp(c, santa.santa_sprite(False, False, 0), 64, 70, 66, 60)
    upscale(icon, 2, ICON)

    banner, c = santa.canvas(469, 100)
    santa.rect(c, (0.07, 0.09, 0.16), 0, 0, 469, 100)
    santa.snow(c, 469, 100, 3.0, 1.0)
    santa.lights(c, 469, 1.0)
    for x, y, rx in ((80, 104, 150), (340, 108, 200)):  # snow drifts
        santa.oval(c, santa.SHADE, x, y, rx, 14)
        santa.oval(c, santa.WHITE, x, y + 3, rx, 13)
    santa.stamp(c, santa.santa_sprite(False, False, 0), 385, 102, 64, 112, scale=0.72)
    santa.gift(c, 320, 87, santa.BULBS[0])
    santa.gift(c, 445, 89, santa.BULBS[3])
    santa.heart(c, 312, 46, 14)
    options = cairo.FontOptions()
    options.set_antialias(cairo.ANTIALIAS_NONE)
    c.set_font_options(options)
    c.select_font_face("DejaVu Sans Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(30)
    for dx, dy, color in ((2, 2, santa.RED_D), (0, 0, santa.WHITE)):
        c.set_source_rgb(*color)
        c.move_to(24 + dx, 58 + dy)
        c.show_text("SANTA PEEK")
    c.set_font_size(11)
    c.set_source_rgb(*santa.GOLD)
    c.move_to(26, 74)
    c.show_text("desktop visits")
    upscale(banner, 2, BANNER)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def install():
    draw_images()
    icons = os.path.join(DATA, "icons/hicolor/256x256/apps")
    os.makedirs(icons, exist_ok=True)
    shutil.copy(ICON, os.path.join(icons, "santa-peek.png"))
    write(os.path.join(DATA, "applications/santa-peek.desktop"), f"""[Desktop Entry]
Type=Application
Name=Santa Peek
Comment={DESCRIPTION}
Exec={HERE}/gui.py
Icon=santa-peek
Terminal=false
Categories=Game;
Actions=full;random;

[Desktop Action full]
Name=Play full show
Exec={HERE}/santa.py full

[Desktop Action random]
Name=Play one random animation
Exec={HERE}/santa.py random
""")


def systemctl(*args):
    subprocess.run(["systemctl", "--user", *args], check=True, capture_output=True, text=True)


def apply_timer(on, minutes):
    write(os.path.join(UNITS, "santa-peek.service"),
          f"[Unit]\nDescription=Santa Peek visit\n\n[Service]\nType=oneshot\nExecStart={HERE}/santa.py\n")
    write(os.path.join(UNITS, "santa-peek.timer"),
          f"[Unit]\nDescription=Santa Peek visits\n\n[Timer]\nOnActiveSec={minutes}min\n"
          f"OnUnitActiveSec={minutes}min\n\n[Install]\nWantedBy=timers.target\n")
    systemctl("daemon-reload")
    if on:
        systemctl("enable", "santa-peek.timer")
        systemctl("restart", "santa-peek.timer")
    else:
        systemctl("disable", "--now", "santa-peek.timer")


def window():
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GObject, Gtk

    if not os.path.exists(BANNER):
        draw_images()
    settings = santa.load_settings()
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    win = Gtk.Window(title="Santa Peek", resizable=False)
    if os.path.exists(ICON):
        win.set_icon_from_file(ICON)
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    win.add(root)
    header = Gtk.Overlay()  # banner with a close button: Hyprland draws no title bar
    header.add(Gtk.Image.new_from_file(BANNER))
    close = Gtk.Button(label="✕", halign=Gtk.Align.END, valign=Gtk.Align.START, margin=8, tooltip_text="Close (Esc)")
    close.get_style_context().add_class("close")
    close.connect("clicked", lambda _: win.destroy())
    header.add_overlay(close)
    root.add(header)
    win.connect("key-press-event", lambda _, event: event.keyval == Gdk.KEY_Escape and win.destroy())
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=16)
    root.add(page)

    def style(widget, name):
        widget.get_style_context().add_class(name)
        return widget

    def label(text, name=None):
        widget = Gtk.Label(label=text, xalign=0)
        return style(widget, name) if name else widget

    def card(parent, title, hint=""):
        box = style(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), "card")
        head = Gtk.Box(spacing=10)
        head.add(label(title, "heading"))
        head.add(label(hint, "muted"))
        box.add(head)
        parent.pack_start(box, True, True, 0)
        return box

    def switch_row(box, text, on):
        """A label with a switch on the right; returns (row, switch)."""
        row = Gtk.Box(spacing=10)
        row.pack_start(label(text), True, True, 0)
        switch = Gtk.Switch(active=on, valign=Gtk.Align.CENTER)
        row.pack_end(switch, False, False, 0)
        box.add(row)
        return row, switch

    def collect():
        return dict(settings, items={name: s.get_active() for name, s in switches.items()},
                    mode="random" if one.get_active() else "full",
                    sound=sound.get_active(), lights=lights.get_active(), snow=snow.get_active(),
                    timer=timer.get_active(), minutes=minutes.get_value_as_int())

    def save(_button=None):
        new = collect()
        try:
            santa.save_settings(new)
            apply_timer(new["timer"], new["minutes"])
        except (OSError, subprocess.CalledProcessError) as error:
            status.set_text(f"Not saved: {getattr(error, 'stderr', None) or error}")
            return False
        settings.update(new)
        status.set_text("✓ Saved")
        return True

    def play(_button, what=None):
        if save():
            subprocess.Popen([os.path.join(HERE, "santa.py"), *([what] if what else [])])

    animations = card(page, "Animations", "▶ tries one")
    grid = Gtk.Grid(column_spacing=10, row_spacing=8, column_homogeneous=True)
    animations.add(grid)
    switches = {}
    for i, (name, text) in enumerate(santa.ITEMS.items()):
        tile = style(Gtk.Box(spacing=8), "tile")
        tile.add(label(EMOJI[name]))
        tile.pack_start(label(text), True, True, 0)
        trial = style(Gtk.Button(label="▶", valign=Gtk.Align.CENTER, tooltip_text=f"Try: {text}"), "try")
        trial.connect("clicked", play, name)
        switches[name] = Gtk.Switch(active=settings["items"][name], valign=Gtk.Align.CENTER)
        tile.add(trial)
        tile.add(switches[name])
        grid.attach(tile, i % 3, i // 3, 1, 1)

    lower = Gtk.Box(spacing=12, homogeneous=True)
    page.add(lower)
    extras = card(lower, "Extras")
    sound, lights, snow = (switch_row(extras, text, settings[key])[1] for text, key in
                           (("🔔  Sound", "sound"), ("💡  Lights", "lights"), ("❄️  Snow", "snow")))

    schedule = card(lower, "Schedule")
    modes = style(style(Gtk.Box(homogeneous=True), "linked"), "segment")
    full = Gtk.RadioButton.new_with_label_from_widget(None, "Full show")
    one = Gtk.RadioButton.new_with_label_from_widget(full, "One random")
    for button in (full, one):
        button.set_mode(False)
        modes.add(button)
    one.set_active(settings["mode"] == "random")
    schedule.add(modes)
    _, timer = switch_row(schedule, "⏰  Visit on a timer", settings["timer"])
    line = Gtk.Box(spacing=8)
    minutes = Gtk.SpinButton.new_with_range(5, 720, 5)
    minutes.set_value(settings["minutes"])
    for widget in (label("Every"), minutes, label("minutes")):
        line.add(widget)
    schedule.add(line)
    timer.bind_property("active", line, "sensitive", GObject.BindingFlags.SYNC_CREATE)

    footer = Gtk.Box(spacing=10)
    page.add(footer)
    status = label("", "muted")
    status.set_line_wrap(True)
    status.set_max_width_chars(50)
    footer.pack_start(status, True, True, 0)
    for text, name, handler in (("Save", "save", save), ("▶  Play now", "play", play)):
        button = style(Gtk.Button(label=text), name)
        button.connect("clicked", handler)
        footer.add(button)

    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    install() if "--install" in sys.argv else window()
