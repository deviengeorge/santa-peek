"""Santa Peek for Windows: Qt overlay, settings window and Task Scheduler timer.

SantaPeek.exe                  open the settings window
SantaPeek.exe play [what]      visit now; what: full, random or an animation name
"""
import math
import os
import subprocess
import sys
import tempfile
import time
import traceback
import winsound

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

import gui
import santa

TASK = "SantaPeek"
CSS = """
QWidget { background: #11162a; color: #eef1fb; font-size: 13px; }
QFrame#card { background: #1b2240; border: 1px solid #2c3561; border-radius: 14px; }
QFrame#tile { background: #232b4f; border-radius: 10px; }
QFrame#card QLabel, QFrame#tile QLabel { background: transparent; border: none; }
QLabel#heading { color: #ffd140; font-weight: bold; font-size: 15px; }
QPushButton, QSpinBox { background: #2f396b; border: none; border-radius: 9px; padding: 7px 16px; }
QPushButton:hover { background: #3b4785; }
QPushButton#try { color: #ffd140; padding: 3px 10px; }
QPushButton#mode:checked { background: #1f8c48; font-weight: bold; }
QPushButton#play { background: #d81b27; font-weight: bold; }
"""


def command(*args):
    """Command line that runs this app again with `args`."""
    base = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(__file__)]
    return base + list(args)


def qimage(surface):
    surface.flush()
    return QImage(bytes(surface.get_data()), surface.get_width(), surface.get_height(),
                  surface.get_stride(), QImage.Format_ARGB32_Premultiplied).copy()


class Overlay(QWidget):
    """See-through, always on top, clicks pass through."""

    def __init__(self, show, on_done):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet("background: transparent")
        self.plan, self.on_done = show, on_done
        self.total = santa.show_length(show)
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.start = time.monotonic()
        self.clock = QTimer(self, timeout=self.tick, interval=33)
        self.clock.start()

    def tick(self):
        if time.monotonic() - self.start >= self.total:
            self.clock.stop()
            self.on_done()
        else:
            self.update()

    def paintEvent(self, _event):
        dpr = self.devicePixelRatioF()  # keep every art pixel the same size on scaled displays
        w, h = (math.ceil(v * dpr / santa.PX) for v in (self.width(), self.height()))
        mouse = QCursor.pos() - self.geometry().topLeft()
        art = santa.scene(w, h, time.monotonic() - self.start, self.plan,
                          (mouse.x() * dpr / santa.PX, mouse.y() * dpr / santa.PX))
        painter = QPainter(self)
        painter.drawImage(QRectF(0, 0, w * santa.PX / dpr, h * santa.PX / dpr), qimage(art))


def play(app, what):
    import msvcrt
    lock = open(os.path.join(tempfile.gettempdir(), "santa-peek.lock"), "w")
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        return  # already visiting
    settings, show = santa.planned_show(what)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        sound = santa.make_soundtrack(folder, show) if settings["sound"] else None
        overlay = Overlay(show, app.quit)
        overlay.show()
        if sound:
            QTimer.singleShot(int(santa.MUSIC_AT * 1000),
                              lambda: winsound.PlaySound(sound, winsound.SND_FILENAME | winsound.SND_ASYNC))
        app.exec()
        winsound.PlaySound(None, 0)


def schtasks(*args):
    return subprocess.run(["schtasks", *args], capture_output=True, text=True,
                          creationflags=subprocess.CREATE_NO_WINDOW)


def apply_timer(on, minutes):
    if on:
        result = schtasks("/Create", "/F", "/SC", "MINUTE", "/MO", str(minutes), "/TN", TASK,
                          "/TR", subprocess.list2cmdline(command("play")))
        if result.returncode:
            raise OSError(result.stderr.strip())
    elif not schtasks("/Query", "/TN", TASK).returncode:
        result = schtasks("/Delete", "/F", "/TN", TASK)
        if result.returncode:
            raise OSError(result.stderr.strip())


class Switch(QAbstractButton):
    def __init__(self, on):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(on)
        self.setFixedSize(44, 24)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1f8c48" if self.isChecked() else "#3a4270"))
        p.drawRoundedRect(self.rect(), 12, 12)
        p.setBrush(QColor("white"))
        p.drawEllipse(22 if self.isChecked() else 2, 2, 20, 20)


def button(text, name, clicked=None):
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.PointingHandCursor)
    if clicked:
        widget.clicked.connect(lambda _=False: clicked())
    return widget


def card(title):
    frame = QFrame(objectName="card")
    box = QVBoxLayout(frame)
    box.addWidget(QLabel(title, objectName="heading"))
    return frame, box


def row(*widgets, stretch=None):
    line = QHBoxLayout()
    for i, widget in enumerate(widgets):
        line.addWidget(widget, 1 if i == stretch else 0)
    return line


def window():
    settings = santa.load_settings()
    page = QWidget()
    root = QVBoxLayout(page)
    root.setContentsMargins(0, 0, 0, 16)
    banner = QLabel()
    banner.setPixmap(QPixmap(gui.BANNER))
    root.addWidget(banner, 0, Qt.AlignHCenter)
    body = QVBoxLayout()
    body.setContentsMargins(16, 4, 16, 0)
    body.setSpacing(12)
    root.addLayout(body)

    status = QLabel()
    switches = {}

    def save():
        new = dict(settings, items={k: s.isChecked() for k, s in switches.items()},
                   mode="random" if one.isChecked() else "full",
                   sound=sound.isChecked(), lights=lights.isChecked(), snow=snow.isChecked(),
                   timer=timer.isChecked(), minutes=minutes.value())
        try:
            santa.save_settings(new)
            apply_timer(new["timer"], new["minutes"])
        except OSError as error:
            status.setText(f"Not saved: {error}")
            return False
        settings.update(new)
        status.setText("✓ Saved")
        return True

    def visit(what=None):
        if save():
            environment = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
            subprocess.Popen(command("play", *([what] if what else [])), env=environment)

    frame, box = card("Animations   (▶ tries one)")
    body.addWidget(frame)
    grid = QGridLayout()
    box.addLayout(grid)
    for i, (name, text) in enumerate(santa.ITEMS.items()):
        tile = QFrame(objectName="tile")
        switches[name] = Switch(settings["items"][name])
        line = row(QLabel(f"{gui.EMOJI[name]}  {text}"), button("▶", "try", lambda n=name: visit(n)),
                   switches[name], stretch=0)
        tile.setLayout(line)
        grid.addLayout(row(tile, stretch=0), i // 3, i % 3)

    lower = QHBoxLayout()
    body.addLayout(lower)
    frame, box = card("Extras")
    lower.addWidget(frame, 1)
    sound, lights, snow = (Switch(settings[k]) for k in ("sound", "lights", "snow"))
    for text, switch in (("🔔  Sound", sound), ("💡  Lights", lights), ("❄️  Snow", snow)):
        box.addLayout(row(QLabel(text), switch, stretch=0))

    frame, box = card("Schedule")
    lower.addWidget(frame, 1)
    full, one = button("Full show", "mode"), button("One random", "mode")
    group = QButtonGroup(page)
    for choice in (full, one):
        choice.setCheckable(True)
        group.addButton(choice)
    (one if settings["mode"] == "random" else full).setChecked(True)
    box.addLayout(row(full, one))
    timer = Switch(schtasks("/Query", "/TN", TASK).returncode == 0)
    box.addLayout(row(QLabel("⏰  Visit on a timer"), timer, stretch=0))
    minutes = QSpinBox(minimum=5, maximum=720, singleStep=5, value=settings["minutes"], suffix=" minutes")
    minutes.setButtonSymbols(QSpinBox.NoButtons)  # styled arrows render broken; use real buttons
    box.addLayout(row(QLabel("Every"), minutes, button("−", "step", minutes.stepDown),
                      button("+", "step", minutes.stepUp), stretch=1))

    body.addLayout(row(status, button("Save", "save", save), button("▶  Play now", "play", visit), stretch=0))

    scroll = QScrollArea()
    scroll.setWidget(page)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setWindowTitle("Santa Peek")
    scroll.setWindowIcon(QIcon(gui.ICON))
    size = page.sizeHint()
    screen = QApplication.primaryScreen().availableGeometry()
    scroll.resize(min(size.width() + 2, screen.width()), min(size.height() + 2, screen.height() - 40))
    return scroll


def selftest(app, folder):
    """Used by CI: render every part of the app and save pictures of it."""
    os.makedirs(folder, exist_ok=True)
    santa.CONFIG = os.path.join(folder, "settings.json")
    settings_window = window()
    settings_window.show()
    app.processEvents()
    settings_window.grab().save(os.path.join(folder, "settings.png"))

    show = santa.build_show(list(santa.ITEMS))
    for i in range(int(santa.show_length(show) * 2)):
        santa.scene(640, 360, i / 2, show, (100, 100))
    santa.make_soundtrack(folder, show)
    os.remove(os.path.join(folder, "merry.wav"))

    overlay = Overlay(santa.build_show(["sleigh"]), app.quit)
    overlay.start -= santa.INTRO + 8  # jump to the flying pass
    overlay.show()
    app.processEvents()
    shot = overlay.grab()
    assert not shot.isNull()
    shot.save(os.path.join(folder, "overlay.png"))

    apply_timer(True, 60)
    assert schtasks("/Query", "/TN", TASK).returncode == 0
    apply_timer(False, 60)
    assert schtasks("/Query", "/TN", TASK).returncode != 0


def main():
    app = QApplication(sys.argv[:1])
    app.setStyleSheet(CSS)
    args = sys.argv[1:]
    if args[:1] == ["--selftest"]:
        try:
            selftest(app, args[1])
        except Exception:
            with open(os.path.join(args[1], "error.txt"), "w") as f:
                f.write(traceback.format_exc())
            sys.exit(1)
    elif args[:1] == ["play"]:
        play(app, args[1] if len(args) > 1 else None)
    else:
        settings_window = window()
        settings_window.show()
        app.exec()


if __name__ == "__main__":
    main()
