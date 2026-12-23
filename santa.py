#!/usr/bin/env python3
"""Pixel-art Santa peeks from the screen corners, walks, naps, blows kisses, flies
his sleigh and
plays We Wish You a Merry Christmas.

./santa.py                  play using your saved settings
./santa.py full|random      every enabled animation, or just one of them
./santa.py sleigh           play one by name (see ITEMS)
./santa.py --png out.png    render one preview frame, no window
"""
import array
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import time
import wave

import cairo

PX = 3                      # screen pixels per art pixel (bigger = bigger Santa)
RATE = 22050
MUSIC_AT = 0.6              # seconds before the music starts
INTRO = 2.0                 # lights slide across the screen before Santa shows
OUTRO = 1.0                 # lights slide away
ENTER = 1.4                 # Santa's entrance animation
SLIDE = 0.7                 # Santa's exit
BEAT = 0.3                  # seconds per quarter note
ANTIC = 3.0                 # seconds per antic
ANTICS_PER_VISIT = 2
CORNERS = [(1, 1), (-1, 1), (1, -1)]  # bottom right, bottom left, top right
ENTRANCES = ["slide", "bounce", "peek", "spin"]
SPECIALS = {"walk": 11.0, "sleep": 23.0, "sleigh": 11.0, "kiss": 6.0}
KISS_AT = 2.0               # seconds into the kiss segment  # name: seconds
STRIDE, CYCLE = 28, 0.72    # walk: foot travel in art pixels, seconds per two steps
# We Wish You a Merry Christmas (traditional): (MIDI note, beats)
SONG = [(62, 1), (67, 1), (67, .5), (69, .5), (67, .5), (66, .5), (64, 1), (64, 1),
        (64, 1), (69, 1), (69, .5), (71, .5), (69, .5), (67, .5), (66, 1), (62, 1),
        (62, 1), (71, 1), (71, .5), (72, .5), (71, .5), (69, .5), (67, 1), (64, 1),
        (62, .5), (62, .5), (64, 1), (69, 1), (66, 1), (67, 2)]
RED, RED_D, WHITE, SHADE = (0.86, 0.10, 0.14), (0.58, 0.04, 0.10), (1, 1, 1), (0.80, 0.85, 0.93)
SKIN, ROSE, INK, GOLD = (1.0, 0.78, 0.64), (0.95, 0.48, 0.45), (0.10, 0.06, 0.10), (1.0, 0.82, 0.25)
GREEN = (0.12, 0.55, 0.25)
BULBS = [(1.0, 0.20, 0.22), (1.0, 0.80, 0.20), (0.22, 0.95, 0.40), (0.25, 0.60, 1.0), (1.0, 0.35, 0.85)]


def oval(c, color, x, y, rx, ry):
    c.save()
    c.translate(x, y)
    c.scale(rx, ry)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.restore()
    c.set_source_rgb(*color)
    c.fill()


def rect(c, color, x, y, w, h):
    c.rectangle(x, y, w, h)
    c.set_source_rgb(*color)
    c.fill()


def poly(c, color, *points):
    c.move_to(*points[0])
    for p in points[1:]:
        c.line_to(*p)
    c.close_path()
    c.set_source_rgb(*color)
    c.fill()


def draw_hat(c):
    # hat
    poly(c, RED, (38, 40), (46, 17), (64, 7), (86, 10), (102, 26), (104, 46), (94, 34), (88, 40))
    poly(c, RED_D, (86, 10), (102, 26), (104, 46), (94, 34), (86, 22))
    oval(c, WHITE, 103, 48, 8, 8)
    rect(c, SHADE, 37, 38, 55, 9)
    for x in range(40, 92, 8):
        oval(c, WHITE, x, 39, 6, 5)
    # holly
    oval(c, GREEN, 48, 37, 6, 3)
    oval(c, GREEN, 57, 36, 6, 3)
    oval(c, RED, 52, 37, 2, 2)


def santa_sprite(blink, wink, wave_phase, gaze=(0, 0), pucker=False):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 112, 124)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_NONE)
    # coat, buttons, fur collar
    oval(c, RED, 66, 122, 36, 34)
    oval(c, RED_D, 90, 122, 12, 30)
    rect(c, WHITE, 61, 98, 11, 26)
    for y in (104, 114):
        rect(c, GOLD, 65, y, 3, 3)
    # waving arm and mitten
    hx, hy = 17 + round(4 * math.sin(wave_phase)), 70 + round(2 * math.cos(wave_phase))
    poly(c, RED, (38, 104), (50, 92), (hx + 8, hy + 8), (hx - 3, hy + 14))
    oval(c, WHITE, hx + 3, hy + 10, 8, 5)
    oval(c, GREEN, hx, hy, 8, 9)
    oval(c, GREEN, hx + 8, hy + 1, 3, 4)
    # beard
    for x, y, r in ((40, 70, 11), (88, 70, 11), (44, 82, 13), (84, 82, 13), (54, 92, 13), (74, 92, 13), (64, 98, 12)):
        oval(c, SHADE, x, y + 1, r, r)
        oval(c, WHITE, x - 1, y - 1, r - 1, r - 1)
    oval(c, WHITE, 64, 78, 24, 18)
    # face
    oval(c, SKIN, 64, 56, 23, 18)
    oval(c, ROSE, 47, 62, 5, 4)
    oval(c, ROSE, 81, 62, 5, 4)
    # eyes follow gaze (-1..1); happy arcs when blinking
    for x, shut in ((54, blink), (74, blink or wink)):
        if shut:
            poly(c, INK, (x - 4, 57), (x, 52), (x + 5, 57), (x + 3, 57), (x, 55), (x - 2, 57))
        else:
            gx, gy = round(gaze[0] * 3), round(gaze[1] * 2)
            oval(c, WHITE, x, 55, 6, 5)
            oval(c, INK, x + gx, 55 + gy, 3, 4)
            rect(c, WHITE, x + gx - 1, 52 + gy, 2, 2)
        oval(c, WHITE, x, 47, 6, 2)
    # smile, moustache, nose
    if not pucker:
        oval(c, RED_D, 64, 75, 6, 5)
        oval(c, ROSE, 64, 77, 4, 2)
    for d in (-1, 1):
        oval(c, SHADE, 64 + d * 10, 71, 12, 5)
        oval(c, WHITE, 64 + d * 10, 69, 12, 5)
        oval(c, WHITE, 64 + d * 21, 66, 4, 4)
    oval(c, ROSE, 64, 64, 7, 6)
    rect(c, (1.0, 0.72, 0.68), 61, 60, 3, 2)
    if pucker:
        oval(c, RED_D, 64, 76, 6, 6)
        oval(c, ROSE, 64, 76, 4, 4)
        rect(c, RED_D, 63, 74, 2, 5)
    draw_hat(c)
    return outlined(s)


def outlined(s):
    """1px warm outline so sprites read on any wallpaper."""
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, s.get_width(), s.get_height())
    o = cairo.Context(out)
    o.set_source_rgb(0.30, 0.08, 0.12)
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        o.mask_surface(s, dx, dy)
    o.set_source_surface(s, 0, 0)
    o.paint()
    return out


def canvas(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_NONE)
    return s, c


def limb(c, color, width, *points):
    c.set_line_width(width)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(*points[0])
    for point in points[1:]:
        c.line_to(*point)
    c.set_source_rgb(*color)
    c.stroke()


def lights(c, w, t):
    step = 40
    c.set_line_width(1)
    for i in range(math.ceil(w / step)):
        x = i * step
        c.move_to(x, 1)
        c.curve_to(x + 12, 15, x + 28, 15, x + step, 1)
        c.set_source_rgb(0.08, 0.28, 0.14)
        c.stroke()
        for j, (bx, by) in enumerate(((x + 9, 9), (x + 20, 12), (x + 31, 9))):
            n = i * 3 + j
            color = BULBS[n % len(BULBS)]
            power = 0.55 + 0.45 * math.sin(t * 4 - n * 0.9)
            for radius, alpha in ((11, 0.07), (7, 0.13), (4, 0.22)):  # stepped glow
                c.arc(bx, by + 4, radius, 0, 2 * math.pi)
                c.set_source_rgba(*color, alpha * power)
                c.fill()
            rect(c, (0.55, 0.50, 0.30), bx - 1, by - 1, 3, 2)
            lit = tuple(v * (0.55 + 0.45 * power) for v in color)
            rect(c, lit, bx - 2, by + 1, 5, 5)
            rect(c, lit, bx - 1, by + 6, 3, 2)
            rect(c, tuple(min(1, v + 0.6 * power) for v in color), bx - 1, by + 2, 2, 2)


def gift(c, x, y, color):
    rect(c, color, x - 5, y - 5, 11, 11)
    rect(c, GOLD, x - 1, y - 5, 3, 11)
    rect(c, GOLD, x - 5, y - 1, 11, 3)
    oval(c, GOLD, x - 3, y - 6, 3, 2)
    oval(c, GOLD, x + 3, y - 6, 3, 2)


def present(c, x, y, part):
    """Big gift held out to you: grows, then the lid pops and sparkles fly."""
    grow = min(1.0, part * 3)
    pop = max(0.0, min(1.0, (part - 0.55) * 4))
    c.save()
    c.translate(x, y)
    c.scale(grow * 2.5, grow * 2.5)
    rect(c, RED, -8, -4, 17, 13)
    rect(c, GOLD, -1, -4, 3, 13)
    lid = -9 - 9 * pop
    rect(c, RED_D, -10, lid, 21, 5)
    rect(c, GOLD, -1, lid, 3, 5)
    oval(c, GOLD, -3, lid - 1, 3, 2)
    oval(c, GOLD, 4, lid - 1, 3, 2)
    if pop:
        for k in range(9):
            a = math.pi * (1.05 + 0.9 * k / 8)
            r = 6 + 14 * ((part * 3 + k * 0.37) % 1)
            sx, sy = r * math.cos(a), -5 + r * math.sin(a)
            rect(c, BULBS[k % len(BULBS)], sx - 1, sy, 3, 1)
            rect(c, BULBS[k % len(BULBS)], sx, sy - 1, 1, 3)
    c.restore()


def ease(p):
    return 1 - (1 - max(0.0, min(1.0, p))) ** 3


def entrance(kind, p):
    """(how far off screen 1..0, extra rotation) at progress p of an entrance."""
    p = max(0.0, min(1.0, p))
    if kind == "bounce":  # overshoots, then settles
        return -2.7 * (p - 1) ** 3 - 1.7 * (p - 1) ** 2, 0.0
    if kind == "peek":  # shy look, duck back, then all the way in
        keys = [(0, 1), (0.25, 0.5), (0.5, 0.5), (0.68, 1), (1, 0)]
        for (a, x), (b, y) in zip(keys, keys[1:]):
            if p <= b:
                return x + (y - x) * ease((p - a) / (b - a)), 0.0
    away = 1 - ease(p)
    return away, away * 2 * math.pi if kind == "spin" else 0.0


def peek(c, w, h, t, local, corner, antics, kind, cursor):
    """Santa pops out of a corner and does `antics`."""
    sx, sy = corner
    visit = visit_length(antics)
    away, spin = entrance(kind, local / ENTER)
    if local > visit - SLIDE:
        away, spin = 1 - ease((visit - local) / SLIDE), 0.0
    n, part = divmod(min(max(0.0, local - ENTER), len(antics) * ANTIC - 1e-6), ANTIC)
    antic = antics[int(n)]
    part /= ANTIC
    swing = math.sin(part * math.pi)  # 0 at both ends, so antics join smoothly

    dx = dy = tilt = 0.0
    if antic == "dance":
        tilt = 0.25 * swing * math.sin(t * 2 * math.pi / (BEAT * 2))
        dy = -6 * swing * abs(math.sin(t * math.pi / BEAT))
    elif antic == "hop":
        dy = -30 * swing * abs(math.sin(part * 3 * math.pi))
    elif antic == "wink":
        tilt = -0.18 * swing
    elif antic == "look":  # leans closer
        dx = -22 * min(1.0, swing * 2)
    elif antic == "watch":
        tilt = -0.15 * min(1.0, swing * 2)
    angle = -0.22 + tilt

    cx, cy = w if sx > 0 else 0, h if sy > 0 else 0
    gaze = (0, 0)  # straight at you
    if antic in ("watch", "gifts"):
        vx, vy = (cursor[0] - (cx - sx * 37)) * sx, (cursor[1] - (cy - sy * 43)) * sy
        length = math.hypot(vx, vy) or 1
        vx, vy = vx / length, vy / length
        gaze = (vx * math.cos(angle) + vy * math.sin(angle), vy * math.cos(angle) - vx * math.sin(angle))

    sprite = santa_sprite(t % 2.3 > 2.15, antic == "wink" and 0.25 < part < 0.75, t * 7, gaze)
    c.save()
    c.translate(cx, cy)
    c.scale(sx, sy)  # mirrored into whichever corner; top ones hang upside down
    c.translate(8 + away * 130 + dx, -24 + dy + away * 60)
    c.rotate(angle + spin)
    c.set_source_surface(sprite, -104, -84)
    c.get_source().set_filter(cairo.FILTER_NEAREST)
    c.paint()
    c.restore()

    showing = ENTER < local < visit - SLIDE
    if showing and antic == "gifts":
        for k in range(5):
            p = part * 1.8 - k * 0.18
            if 0 < p < 1:
                x = cx - sx * (70 + p * (90 + k * 30))
                arc = math.sin(p * math.pi * 0.8) * (80 + k * 12) if sy > 0 else 0
                gift(c, x, cy - sy * 65 - arc + p * p * (90 if sy > 0 else 150), BULBS[k])
    if showing and antic == "present":
        present(c, cx - sx * 125, h - 50 if sy > 0 else 100, part)


SACK, SACK_D, SACK_L = (0.55, 0.35, 0.17), (0.38, 0.22, 0.11), (0.70, 0.49, 0.26)
BOOT, BOOT_L = (0.16, 0.10, 0.13), (0.38, 0.28, 0.32)


def side_head(c, hy, blink, yawn, flop):
    """Profile head and hat facing right; hy shifts it vertically."""
    oval(c, SKIN, 59, 36 + hy, 11, 11)
    oval(c, SKIN, 54, 38 + hy, 3, 4)
    for x, y, r in ((58, 48, 8), (65, 51, 9), (62, 58, 8), (68, 58, 6), (55, 53, 6)):
        oval(c, SHADE, x, y + hy + 1, r, r)
        oval(c, WHITE, x + 1, y + hy - 1, r - 1, r - 1)
    if yawn:
        oval(c, RED_D, 71, 48 + hy, 4, 6)
    oval(c, WHITE, 69, 43 + hy, 8, 4)  # moustache
    oval(c, WHITE, 76, 45 + hy, 3, 3)
    oval(c, ROSE, 72, 38 + hy, 5, 4)   # nose sticks out in profile
    rect(c, (1.0, 0.72, 0.68), 72, 35 + hy, 3, 2)
    oval(c, ROSE, 63, 41 + hy, 3, 2)
    if blink or yawn:
        rect(c, INK, 63, 33 + hy, 6, 2)
    else:
        rect(c, INK, 64, 31 + hy, 4, 6)
        rect(c, WHITE, 66, 32 + hy, 2, 2)
    limb(c, WHITE, 3, (61, 28 + hy), (70, 27 + hy))
    # floppy hat, tail bouncing behind
    poly(c, RED, (46, 29 + hy), (49, 14 + hy), (61, 9 + hy), (71, 18 + hy), (72, 27 + hy))
    poly(c, RED, (50, 14 + hy), (58, 11 + hy), (36, 18 + hy + flop), (30, 31 + hy + flop), (38, 26 + hy + flop))
    limb(c, RED_D, 3, (52, 13 + hy), (38, 21 + hy + flop), (32, 30 + hy + flop))
    oval(c, SHADE, 31, 33 + hy + flop, 6, 6)
    oval(c, WHITE, 30, 32 + hy + flop, 5, 5)
    limb(c, SHADE, 8, (47, 29 + hy), (71, 26 + hy))
    limb(c, WHITE, 5, (47, 28 + hy), (71, 25 + hy))


def side_santa(phase, walking=True, wave_t=None, blink=False, yawn=False, sack=True):
    """Profile Santa facing right on a 100x112 canvas, feet on y=108.

    phase: 0..1 through two steps, held on 12 drawings like hand animation.
    """
    s, c = canvas(100, 112)
    phase = int(phase * 12) / 12
    bob = -round(2.5 * abs(math.sin(phase * 2 * math.pi))) if walking else 0
    swing = math.sin(phase * 2 * math.pi) if walking else 0

    def leg(offset, pants, boot, shine):
        p = (phase + offset) % 1
        if not walking:
            x, lift = 50 + (7 if offset else -5), 0
        elif p < 0.5:  # planted: slides back under the body
            x, lift = 51 + STRIDE / 2 - STRIDE * p * 2, 0
        else:  # swinging forward, lifted
            x, lift = 51 - STRIDE / 2 + STRIDE * (p - 0.5) * 2, 9 * math.sin((p - 0.5) * 2 * math.pi)
        y = 101 - lift
        limb(c, pants, 11, (49, 84 + bob), ((49 + x) / 2 + 3, (84 + bob + y) / 2), (x, y - 3))
        poly(c, boot, (x - 6, y - 7), (x + 4, y - 7), (x + 6, y - 1), (x + 12, y + 2), (x + 12, y + 7), (x - 7, y + 7))
        rect(c, shine, x - 4, y - 5, 3, 7)
        rect(c, WHITE, x - 7, y - 9, 13, 4)

    leg(0.5, RED_D, INK, BOOT)  # far leg, darker
    leg(0.0, RED, BOOT, BOOT_L)  # near leg, thigh hidden by the coat

    # sack over the far shoulder
    sway = round(1.5 * swing)
    if sack:
        oval(c, SACK_D, 26 - sway, 58 + bob, 20, 23)
        oval(c, SACK, 25 - sway, 55 + bob, 17, 19)
        oval(c, SACK_L, 19 - sway, 48 + bob, 6, 7)
        rect(c, GREEN, 22 - sway, 30 + bob, 11, 10)
        rect(c, GOLD, 26 - sway, 30 + bob, 3, 10)
        poly(c, SACK, (28, 38 + bob), (46, 46 + bob), (40, 56 + bob), (26, 48 + bob))
        limb(c, GOLD, 2, (30, 40 + bob), (38, 50 + bob))

    # coat: big round belly, shaded back, fur hem
    oval(c, RED_D, 49, 71 + bob, 19, 21)
    oval(c, RED, 54, 70 + bob, 18, 20)
    oval(c, (0.95, 0.28, 0.28), 63, 61 + bob, 4, 6)
    poly(c, RED, (33, 72 + bob), (68, 72 + bob), (70, 89 + bob), (31, 89 + bob))
    limb(c, SHADE, 7, (33, 89 + bob), (68, 89 + bob))
    limb(c, WHITE, 5, (33, 88 + bob), (68, 88 + bob))
    limb(c, INK, 6, (33, 76 + bob), (70, 76 + bob))
    rect(c, GOLD, 63, 71 + bob, 9, 10)
    rect(c, INK, 66, 74 + bob, 4, 4)

    # head, drawn a little late so it lags the body
    flop = round(3 * math.sin(phase * 4 * math.pi - 1)) if walking else 0
    side_head(c, bob + (1 if walking and bob == 0 else 0), blink, yawn, flop)

    # near arm: swings opposite the near leg, or waves
    shoulder = (50, 57 + bob)
    if wave_t is None:
        elbow = (50 - 7 * swing, 68 + bob)
        hand = (54 - 16 * swing, 76 + bob - 3 * abs(swing))
    else:
        elbow = (38, 58 + bob)
        hand = (31 + 4 * math.sin(wave_t * 10), 43 + bob)
    limb(c, RED_D, 13, shoulder, elbow, hand)
    limb(c, RED, 10, shoulder, elbow, hand)
    oval(c, WHITE, hand[0], hand[1], 6, 6)
    oval(c, GREEN, hand[0] + (2 if wave_t is None else -1), hand[1] + (3 if wave_t is None else -4), 6, 6)
    return outlined(s)


WOOD, WOOD_D, WOOD_L = (0.60, 0.36, 0.18), (0.38, 0.20, 0.10), (0.76, 0.52, 0.28)
BLUE, BLUE_D, BLUE_L = (0.22, 0.38, 0.80), (0.14, 0.24, 0.56), (0.45, 0.62, 0.95)


def mix(a, b, k):
    return a + (b - a) * k


def bed():
    """Wooden bed, 160x72, floor on y=70, headboard on the left."""
    s, c = canvas(160, 72)
    for x, top in ((4, 6), (144, 24)):  # head and foot boards
        rect(c, WOOD, x, top, 11, 70 - top)
        rect(c, WOOD_D, x + 7, top, 4, 70 - top)
        oval(c, WOOD_L, x + 5, top, 7, 6)
    rect(c, WOOD, 14, 48, 132, 11)
    rect(c, WOOD_L, 14, 48, 132, 3)
    rect(c, WOOD_D, 14, 56, 132, 3)
    rect(c, WHITE, 14, 38, 132, 11)  # mattress
    rect(c, SHADE, 14, 45, 132, 4)
    oval(c, SHADE, 34, 36, 20, 8)    # pillow
    oval(c, WHITE, 33, 33, 18, 7)
    return outlined(s)


def blanket(pulled, breath):
    """Pulled up from the feet; pulled: 0..1. Same 160x72 space as bed()."""
    s, c = canvas(160, 72)
    edge = mix(132, 50, pulled)
    lift = 3 * breath * pulled
    belly = min(1.0, max(0.0, (100 - edge) / 30))
    poly(c, BLUE, (edge, 30 - 10 * belly - lift), (edge + 18, 16 + 8 * (1 - belly) - lift), (edge + 42, 18),
         (118, 20), (132, 9), (146, 18), (146, 54), (edge, 54))
    poly(c, BLUE_D, (edge, 46), (146, 46), (146, 54), (edge, 54))
    for x in range(int(edge) + 14, 140, 22):  # stitched stars
        rect(c, GOLD, x - 3, 38, 7, 1)
        rect(c, GOLD, x, 35, 1, 7)
    limb(c, WHITE, 5, (edge, 31 - 10 * belly - lift), (edge + 1, 50))  # folded sheet
    return outlined(s)


def resting_santa(lie, raise_arms=0.0, eyes_shut=False, yawn=False):
    """Puppet: lie 0 sits facing right, 1 lies on his back. Hip at (80, 80) of 170x120."""
    s, c = canvas(170, 120)
    hx, hy = 80, 80

    def leg(dx, pants, boot):
        knee = (hx + mix(19, 21, lie) + dx, hy + mix(3, 1, lie))
        foot = (hx + mix(22, 41, lie) + dx, hy + mix(22, 2, lie))
        limb(c, pants, 12, (hx + dx, hy + 2), knee, foot)
        c.save()
        c.translate(*foot)
        c.rotate(-math.pi / 2 * lie)  # toes point up once he lies down
        rect(c, WHITE, -7, -4, 13, 4)
        poly(c, boot, (-6, 0), (5, 0), (6, 4), (13, 6), (13, 12), (-7, 12))
        c.restore()

    leg(-4, RED_D, INK)
    c.save()  # torso and head swing back around the hip
    c.translate(hx, hy)
    c.rotate(-math.pi / 2 * lie)
    c.translate(-49, -84)
    oval(c, RED_D, 49, 71, 18, 20)
    oval(c, RED, 54, 70, 17, 19)
    poly(c, RED, (34, 72), (68, 72), (68, 87), (36, 87))
    limb(c, INK, 6, (36, 77), (69, 77))
    rect(c, GOLD, 62, 72, 9, 10)
    rect(c, INK, 65, 75, 4, 4)
    side_head(c, 0, eyes_shut, yawn, 0)
    elbow = (mix(52, 36, raise_arms), mix(70, 46, raise_arms))
    hand = (mix(64, 40, raise_arms), mix(72, 16, raise_arms))
    for color, width in ((RED_D, 13), (RED, 10)):
        limb(c, color, width, (50, 57), elbow, hand)
    oval(c, WHITE, hand[0], hand[1], 6, 6)
    oval(c, GREEN, hand[0] + 2, hand[1] - 2 * raise_arms + 2 * (1 - raise_arms), 6, 6)
    c.restore()
    leg(2, RED, BOOT)
    return outlined(s)


def heart(c, x, y, size):
    c.save()
    c.translate(x, y)
    c.scale(size / 16, size / 16)
    for grow, color in ((1.18, INK), (1.0, (0.95, 0.15, 0.30))):
        oval(c, color, -7, -5, 9 * grow, 9 * grow)
        oval(c, color, 7, -5, 9 * grow, 9 * grow)
        poly(c, color, (-15.5 * grow, -1), (15.5 * grow, -1), (0, 17 * grow))
    oval(c, (1.0, 0.65, 0.72), -9, -8, 3, 3)
    c.restore()


def poof(c, x, y, p):
    """Snow puff that hides a pose change. p: 0..1."""
    if not 0 < p < 1:
        return
    size = math.sin(p * math.pi)
    for k in range(14):
        a = k * 2.4
        reach = 10 + 45 * p + (k % 3) * 8
        px, py = x + reach * math.cos(a) * 1.3, y + reach * math.sin(a) * 0.7
        oval(c, SHADE, px, py, 1 + 17 * size, 1 + 15 * size)
        oval(c, WHITE, px - 2, py - 2, 1 + 13 * size, 1 + 11 * size)


def stamp(c, surface, x, y, px, py, angle=0.0, scale=1.0, flip=False):
    """Draw `surface` so its point (px, py) lands on (x, y)."""
    c.save()
    c.translate(round(x), round(y))
    c.scale(-scale if flip else scale, scale)
    c.rotate(angle)
    c.set_source_surface(surface, -px, -py)
    c.get_source().set_filter(cairo.FILTER_NEAREST)
    c.paint()
    c.restore()


def walk(c, w, h, t, local, leftward):
    """Side-view stroll from one bottom side to the other; stops midway to wave."""
    stop_at, stop_for = 4.2, 1.8
    moving = not stop_at <= local < stop_at + stop_for
    walked = local if local < stop_at else max(stop_at, local - stop_for)
    speed = STRIDE * 2 / CYCLE  # matches the planted foot, so nothing skates
    x = -60 + walked * speed
    sprite = side_santa(walked / CYCLE % 1, moving, None if moving else t, t % 2.3 > 2.15)
    stamp(c, sprite, w - x if leftward else x, h - 1, 50, 109, flip=leftward)


def snore(c, x, y, t):
    for k in range(3):
        p = (t * 0.45 + k / 3) % 1
        zx, zy, size = x + p * 30 + 4 * math.sin(p * 6), y - p * 55, 4 + p * 8
        for width, color in ((4, INK), (2, WHITE)):
            c.set_line_width(width)
            c.move_to(zx, zy)
            c.line_to(zx + size, zy)
            c.line_to(zx, zy + size)
            c.line_to(zx + size, zy + size)
            c.set_source_rgb(*color)
            c.stroke()


def sleep_times(w):
    """Seconds at which each step of the nap ends."""
    times = [(w // 2 + 180) / (STRIDE * 2 / CYCLE * 1.45)]  # walking in
    for seconds in (1.4, 0.5, 2.0, 1.3, 1.0, 4.5, 0.7, 1.1, 0.5, 1.4):
        times.append(times[-1] + seconds)
    return times


def sleep(c, w, h, t, local, leftward):
    """Drags his bed in, stretches, lies down, tucks in, snores, then takes it away."""
    speed, mid, ground = STRIDE * 2 / CYCLE * 1.45, w // 2, h - 1
    arrive, back, hop, stretch, down, tuck, snooze, untuck, rise, hopoff, forth = sleep_times(w)
    c.save()
    if leftward:
        c.translate(w, 0)
        c.scale(-1, 1)

    def walking(x, flip=False, **kw):
        stamp(c, side_santa(local * 1.45 / CYCLE % 1, sack=False, **kw), x, ground, 50, 109, flip=flip)

    bed_x = mid
    if local < arrive:
        bed_x = -180 + local * speed
    elif local > forth:
        bed_x = mid + (local - forth) * speed
    stamp(c, bed(), bed_x, ground, 80, 70)

    if local < arrive or local > forth:  # dragging it on a rope
        limb(c, GOLD, 2, (bed_x + 68, ground - 20), (bed_x + 108, ground - 34))
        walking(bed_x + 118)
    elif local < back:  # strolls back to the middle of the bed
        walking(mix(mid + 118, mid + 4, (local - arrive) / (back - arrive)), flip=True)
    elif hopoff <= local:  # back to the front of the bed to grab the rope
        walking(mix(mid + 4, mid + 118, (local - hopoff) / (forth - hopoff)))
    else:
        sit_y = ground - 40
        lie = arms = tucked = breath = 0.0
        eyes = yawn = False
        y = sit_y
        if local < hop:
            y = mix(ground - 25, sit_y, ease((local - back) / (hop - back))) - 8 * math.sin((local - back) / (hop - back) * math.pi)
        elif local < stretch:
            arms = math.sin((local - hop) / (stretch - hop) * math.pi)
            eyes = yawn = arms > 0.5
        elif local < down:
            lie = (local - stretch) / (down - stretch)
        elif local < snooze:
            lie, eyes = 1.0, True
            tucked = ease((local - down) / (tuck - down))
            if local > tuck:
                breath = 0.5 - 0.5 * math.cos((local - tuck) * 2.4)
        elif local < untuck:
            lie, tucked = 1.0, 1 - ease((local - snooze) / (untuck - snooze))
        elif local < rise:
            lie = 1 - (local - untuck) / (rise - untuck)
        else:
            y = mix(sit_y, ground - 25, ease((local - rise) / (hopoff - rise)))
        lie = lie * lie * (3 - 2 * lie)
        lie = round(lie * 8) / 8  # held drawings, like hand animation
        stamp(c, resting_santa(lie, arms, eyes, yawn), mid + 4, y - 7 * lie, 80, 80)
        if tucked > 0.02:
            stamp(c, blanket(tucked, breath), mid, ground, 80, 70)
    c.restore()
    if tuck < local < snooze:
        snore(c, w - (mid - 36) if leftward else mid - 36, ground - 78, t)


def kiss(c, w, h, t, local, _leftward):
    """Pops up in the middle, puckers, and blows you a giant heart."""
    end = SPECIALS["kiss"]
    up = ease(local / 0.7) * ease((end - local) / 0.6)
    blown = local - KISS_AT
    pucker = KISS_AT - 0.7 < local < KISS_AT + 0.6
    sprite = santa_sprite(pucker or t % 2.3 > 2.15, False, t * 7, pucker=pucker)
    lean = 1.0 + 0.25 * math.sin(max(0.0, min(1.0, (local - KISS_AT + 0.7) / 1.0)) * math.pi)
    stamp(c, sprite, w / 2, h + (1 - up) * 260, 64, 124, scale=2 * lean)
    if blown > 0:
        grow = ease(blown / 1.6)
        fade = max(0.0, min(1.0, (2.8 - blown) / 0.6))
        c.push_group()
        heart(c, w / 2, mix(h - 100, h * 0.29, grow), 4 + 76 * grow)
        for k in range(10):
            a, reach = k * 2 * math.pi / 10 + 0.3, 60 + 220 * ease(blown / 2.2)
            heart(c, w / 2 + reach * math.cos(a), h * 0.45 + reach * 0.6 * math.sin(a), 9 + k % 3 * 4)
        c.pop_group_to_source()
        c.paint_with_alpha(fade)


def reindeer(c, x, y, t, red_nose):
    """Faces left; (x, y) is the middle of its body."""
    brown, dark, tan = (0.55, 0.33, 0.18), (0.33, 0.18, 0.09), (0.85, 0.65, 0.42)
    c.set_line_width(4)
    for k, leg in enumerate((-13, -7, 9, 15)):
        a = 0.6 * math.sin(t * 11 + k * 1.7)
        c.move_to(x + leg, y + 5)
        c.line_to(x + leg + 17 * math.sin(a), y + 5 + 17 * math.cos(a))
        c.set_source_rgb(*dark)
        c.stroke()
    oval(c, brown, x, y, 20, 11)
    oval(c, tan, x + 18, y - 6, 4, 5)
    poly(c, brown, (x - 18, y - 2), (x - 26, y - 22), (x - 14, y - 20), (x - 8, y - 6))
    oval(c, brown, x - 24, y - 22, 10, 8)
    oval(c, tan, x - 31, y - 19, 6, 5)
    oval(c, (1.0, 0.15, 0.15) if red_nose else INK, x - 36, y - 21, 3, 3)
    rect(c, INK, x - 25, y - 25, 3, 3)
    c.set_line_width(2)
    for branch in (((-22, -28), (-20, -40), (-26, -45)), ((-20, -38), (-12, -43))):
        c.move_to(x + branch[0][0], y + branch[0][1])
        for bx, by in branch[1:]:
            c.line_to(x + bx, y + by)
        c.set_source_rgb(*tan)
        c.stroke()
    rect(c, RED, x - 17, y - 8, 4, 16)
    rect(c, GOLD, x - 16, y - 2, 3, 3)


def sleigh_team(t):
    """Two reindeer pulling Santa in his sleigh, facing left, on a 300x140 canvas."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 300, 140)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_NONE)
    c.set_line_width(1)
    c.move_to(30, 66)
    c.line_to(198, 92)
    c.set_source_rgb(*GOLD)
    c.stroke()
    reindeer(c, 56, 82 + 3 * math.sin(t * 6), t, True)
    reindeer(c, 126, 86 + 3 * math.sin(t * 6 + 2), t + 0.4, False)
    oval(c, (0.45, 0.28, 0.14), 268, 68, 22, 24)  # toy sack
    oval(c, GREEN, 270, 45, 9, 4)
    stamp(c, santa_sprite(t % 2.3 > 2.15, False, t * 8), 232, 100, 64, 112, scale=0.65)
    poly(c, RED, (186, 74), (200, 70), (210, 90), (252, 92), (282, 68), (292, 76), (280, 112), (200, 112))
    poly(c, RED_D, (202, 104), (283, 104), (280, 112), (200, 112))
    c.set_line_width(3)
    c.set_source_rgb(*GOLD)
    c.move_to(186, 74)
    c.line_to(200, 70)
    c.line_to(210, 90)
    c.line_to(252, 92)
    c.line_to(282, 68)
    c.line_to(292, 76)
    c.stroke()
    for x in (212, 262):
        c.move_to(x, 112)
        c.line_to(x, 122)
    c.move_to(186, 114)
    c.curve_to(184, 126, 196, 123, 210, 123)
    c.line_to(290, 123)
    c.stroke()
    return s


def sleigh(c, w, h, t, local, leftward):
    """First races along the bottom and leaves, then comes back flying through the middle."""
    ground, flying = local < 4.6, local >= 5.0
    if not ground and not flying:
        return
    took, start = (4.6, 0.0) if ground else (SPECIALS["sleigh"] - 5.0, 5.0)

    def path(when):
        p = (when - start) / took
        x = w + 160 - p * (w + 320)  # middle of the team, going left
        if ground:
            return x, h - 45 - abs(math.sin(when * 9)) * 2
        return x, h * 0.5 - 28 * math.sin(p * 2 * math.pi)

    x, y = path(local)
    c.save()
    if leftward != ground:  # second pass comes back the other way
        c.translate(w, 0)
        c.scale(-1, 1)
    if ground:
        for k in range(26):  # snow thrown up by the runners
            age = (t * 2.2 + k * 0.137) % 1
            oval(c, WHITE if k % 2 else SHADE, x + 60 + age * 110, h - 4 - math.sin(age * math.pi) * (6 + k % 5 * 4),
                 1 + 3 * (1 - age), 1 + 3 * (1 - age))
    else:
        for k in range(18):
            bx, by = path(local - k * 0.07)
            bx, by = bx + 150, by + 30 + 9 * math.sin(k * 2.4 + t * 8)
            color = BULBS[(k + int(t * 6)) % len(BULBS)]
            rect(c, color, bx - 2, by, 5, 1)
            rect(c, color, bx, by - 2, 1, 5)
        for k, moment in enumerate((6.6, 7.7, 8.8)):
            fall = local - moment
            if fall > 0:
                gx, gy = path(moment)
                gift(c, gx + 80, gy + 30 + 60 * fall * fall, BULBS[k])
    stamp(c, sleigh_team(t), x, y, 150, 80)
    c.restore()


def snow(c, w, h, t, strength):
    if strength <= 0:
        return
    for k in range(110):
        depth = k % 3  # far flakes are small, slow and faint
        x = (k * 97.3 + 14 * math.sin(t * 0.9 + k)) % w
        y = (k * 53.7 + t * (14 + 11 * depth + k % 7)) % h
        c.rectangle(int(x), int(y), 1 + depth // 2 * 1 + (k % 11 == 0), 1 + depth // 2 + (k % 11 == 0))
        c.set_source_rgba(1, 1, 1, (0.45 + 0.25 * depth) * strength)
        c.fill()


ITEMS = {  # everything the settings window can switch on and off
    "look": "Looks at you", "watch": "Follows your mouse", "present": "Gives a present",
    "gifts": "Tosses gifts", "dance": "Dances", "wink": "Winks", "hop": "Hops",
    "walk": "Walks across", "sleep": "Goes to bed", "sleigh": "Flies the sleigh", "kiss": "Blows a kiss",
}
DEFAULTS = {"mode": "full", "items": {name: True for name in ITEMS}, "sound": True,
            "lights": True, "snow": True, "timer": True, "minutes": 60}
CONFIG = os.path.join(os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                      "santa-peek", "settings.json")
SHOWN = {"lights": True, "snow": True}  # set from the settings before playing


def load_settings():
    """Saved settings over the defaults; a missing or damaged file gives the defaults."""
    settings = dict(DEFAULTS, items=dict(DEFAULTS["items"]))
    try:
        with open(CONFIG) as f:
            saved = json.load(f)
        settings["items"].update({k: bool(v) for k, v in saved.pop("items", {}).items() if k in ITEMS})
        settings.update({k: v for k, v in saved.items() if type(v) is type(DEFAULTS.get(k))})
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    return settings


def save_settings(settings):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG + ".tmp", "w") as f:
        json.dump(settings, f, indent=2)
    os.replace(CONFIG + ".tmp", CONFIG)


def footprints(name, w, local):
    """[(x, moment made)] left in the snow by a walking segment, for a left-to-right walk."""
    speed = STRIDE * 2 / CYCLE
    prints = []
    if name == "walk":
        for k in range(int((w + 120) / STRIDE) + 1):
            moment = k * STRIDE / speed
            prints.append((-60 + k * STRIDE, moment if moment < 4.2 else moment + 1.8))
    elif name == "sleep":
        speed *= 1.45
        times = sleep_times(w)
        for k in range(int(times[0] * speed / STRIDE) + 1):
            prints.append((-62 + k * STRIDE, k * STRIDE / speed))
        for k in range(int((w / 2 + 60) / STRIDE) + 1):
            prints.append((w // 2 + 118 + k * STRIDE, times[-1] + k * STRIDE / speed))
    return [(x, moment) for x, moment in prints if moment <= local]


def snow_ground(c, w, h, t, show):
    """Snow piles up along the bottom and keeps the footprints and sleigh tracks."""
    total = show_length(show)
    depth = ease(t / INTRO) * (0.5 + 0.5 * min(1.0, t / (total * 0.6))) * ease((total - t) / OUTRO)
    if depth <= 0:
        return
    for x in range(0, w, 2):
        drift = 9 + 3 * math.sin(x / 37) + 2 * math.sin(x / 13 + 1)
        drift += 9 * (max(0, 1 - x / 60) + max(0, 1 - (w - x) / 60))  # deeper in the corners
        top = h - round(drift * depth)
        rect(c, WHITE, x, top, 2, h - top)
        rect(c, SHADE, x, top + 4, 2, 1) if (x // 2) % 5 < 2 else None

    begin = INTRO
    for name, seconds, args in show:
        local = t - begin
        begin += seconds
        if local <= 0 or name not in ("walk", "sleep", "sleigh"):
            continue
        leftward = args[0]
        if name == "sleigh":
            # ground pass runs for 4.6s; the tracks then fade
            fade = max(0.0, min(1.0, (14 - local) / 3))
            rear = w + 300 - min(local, 4.6) / 4.6 * (w + 320)
            if rear < w and fade > 0:
                start = max(0, rear) if leftward else 0
                c.rectangle(start, h - 6, w - max(0, rear), 1)
                c.rectangle(start, h - 3, w - max(0, rear), 1)
                c.set_source_rgba(0.55, 0.64, 0.82, fade * depth)
                c.fill()
            continue
        mirrored = leftward
        for k, (x, moment) in enumerate(footprints(name, w, local)):
            fade = max(0.0, min(1.0, (14 - (local - moment)) / 3))
            if fade > 0:
                c.rectangle((w - x - 8) if mirrored else x, h - (7 if k % 2 else 4), 8, 2)
                c.set_source_rgba(0.55, 0.64, 0.82, fade * depth)
                c.fill()


def scene(w, h, t, show, cursor):
    """One frame at art resolution.

    show: [(name, seconds, args)] in play order; cursor: mouse position in art pixels.
    """
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_NONE)
    total = show_length(show)

    # lights sweep in from the left, and leave to the right
    shift = -(1 - ease(t / INTRO)) * (w + 40) + (1 - ease((total - t) / OUTRO)) * (w + 40)
    if SHOWN["lights"]:
        c.save()
        c.translate(round(shift), 0)
        lights(c, w, t)
        c.restore()

    local = t - INTRO
    for name, seconds, args in show:
        if 0 <= local < seconds:
            if name == "peek":
                peek(c, w, h, t, local, *args, cursor)
            else:
                {"walk": walk, "sleep": sleep, "sleigh": sleigh, "kiss": kiss}[name](c, w, h, t, local, *args)
            break
        local -= seconds
    if SHOWN["snow"]:
        snow_ground(c, w, h, t, show)
        snow(c, w, h, t, min(1.0, t / INTRO, max(0.0, total - t) / OUTRO))
    return s


def show_length(show):
    return INTRO + sum(seconds for _, seconds, _ in show) + OUTRO


def visit_length(antics):
    return ENTER + SLIDE + len(antics) * ANTIC


def build_show(enabled, only_one=False):
    """[(segment, seconds, args)] from the enabled ITEMS names, in random order."""
    enabled = [name for name in ITEMS if name in enabled]
    if only_one and enabled:
        enabled = [random.choice(enabled)]
    antics = [name for name in enabled if name not in SPECIALS]
    random.shuffle(antics)
    groups = [antics[i:i + ANTICS_PER_VISIT] for i in range(0, len(antics), ANTICS_PER_VISIT)]
    corners, kinds = random.sample(CORNERS, len(CORNERS)), random.sample(ENTRANCES, len(ENTRANCES))
    show = [("peek", visit_length(group), (corners[i % len(corners)], group, kinds[i % len(kinds)]))
            for i, group in enumerate(groups)]
    show += [(name, SPECIALS[name], (random.random() < 0.5,)) for name in enabled if name in SPECIALS]
    random.shuffle(show)
    return show


def planned_show(what=None):
    """(settings, show) for a visit; also applies the lights and snow switches."""
    settings = load_settings()
    SHOWN.update({k: settings[k] for k in SHOWN})
    if what in ITEMS:
        return settings, build_show([what])
    enabled = [name for name, on in settings["items"].items() if on]
    return settings, build_show(enabled, (what or settings["mode"]) == "random")


def cursor_position(fallback):
    # ponytail: assumes one monitor at 0x0; subtract the monitor offset if a second one appears
    try:
        text = subprocess.run(["hyprctl", "cursorpos"], capture_output=True, text=True, timeout=0.2).stdout
        x, y = text.split(",")
        return int(x) / PX, int(y) / PX
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return fallback


def music_box():
    """One pass of SONG as samples."""
    data = array.array("h")
    for note, beats in SONG:
        freq = 440 * 2 ** ((note + 12 - 69) / 12)
        count = int(RATE * beats * BEAT)
        for i in range(count):
            t = i / RATE
            env = min(1.0, t / 0.005, (count - i) / RATE / 0.01) * math.exp(-4 * t)
            a = 2 * math.pi * freq * t
            data.append(int(7000 * env * (math.sin(a) + 0.3 * math.sin(2 * a) + 0.15 * math.sin(3 * a))))
    return data


def jingle():
    """One shake of sleigh bells."""
    noise = random.Random(7)
    out = array.array("h")
    for i in range(int(RATE * 0.22)):
        t = i / RATE
        ring = sum(math.sin(2 * math.pi * f * t) for f in (2350, 3140, 4400, 5270, 6650)) / 5
        rattle = noise.uniform(-1, 1) * math.exp(-60 * (t % 0.028))
        out.append(int(9000 * math.exp(-16 * t) * (ring * 1.6 + rattle * 0.5)))
    return out


def smooch():
    """Loud cartoon kiss: a hum, a rising suck, then the smack."""
    noise = random.Random(3)
    out, phase = array.array("h"), 0.0
    for i in range(int(RATE * 0.8)):
        t = i / RATE
        if t < 0.28:  # mmm
            v = 0.45 * math.sin(2 * math.pi * 190 * t) * min(1.0, t / 0.05)
        elif t < 0.55:  # suck
            k = (t - 0.28) / 0.27
            phase += 2 * math.pi * (500 + 2600 * k * k) / RATE
            v = (0.35 + 0.6 * k) * (0.75 * math.sin(phase) + 0.25 * noise.uniform(-1, 1))
        else:  # smack
            k = t - 0.55
            v = math.exp(-22 * k) * (math.sin(2 * math.pi * 320 * k) + noise.uniform(-1, 1))
        out.append(int(max(-1.0, min(1.0, v)) * 31000))
    return out


def make_soundtrack(folder, show):
    """Music, sleigh bells and the kiss, mixed to match `show`. Returns the wav path."""
    total = show_length(show)
    mixed = [0.0] * int((total - MUSIC_AT) * RATE)

    def add(samples, at, gain=1.0):
        start = max(0, int((at - MUSIC_AT) * RATE))
        for i, v in zip(range(start, len(mixed)), samples):
            mixed[i] += v * gain

    windows, at = {}, INTRO
    for name, seconds, _ in show:
        windows[name] = (at, seconds)
        at += seconds

    def volume(when):  # quiet for the nap, out of the way for the kiss
        for name, level in (("sleep", 0.35), ("kiss", 0.25)):
            if name in windows and 0 <= when - windows[name][0] < windows[name][1]:
                return level
        return 1.0

    song = music_box()
    for n in range(math.ceil(len(mixed) / len(song))):
        start = n * len(song)
        for i in range(start, min(len(mixed), start + len(song))):
            mixed[i] += song[i - start] * volume(MUSIC_AT + i / RATE)

    shake = jingle()
    for name, gain in (("sleigh", 1.0), ("walk", 0.45)):
        if name in windows:
            begin, seconds = windows[name]
            for k in range(int(seconds / BEAT)):
                add(shake, begin + k * BEAT, gain)
    for k in range(int(INTRO / BEAT)):
        add(shake, MUSIC_AT + k * BEAT, 0.8)
    if "kiss" in windows:
        add(smooch(), windows["kiss"][0] + KISS_AT - 0.55)

    path = os.path.join(folder, "merry.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(array.array("h", (max(-32767, min(32767, int(v))) for v in mixed)).tobytes())
    return path


def cursor_position(fallback):
    # ponytail: assumes one monitor at 0x0; subtract the monitor offset if a second one appears
    try:
        text = subprocess.run(["hyprctl", "cursorpos"], capture_output=True, text=True, timeout=0.2).stdout
        x, y = text.split(",")
        return int(x) / PX, int(y) / PX
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return fallback


def run(what=None):
    """what: None (saved mode), "full", "random" or one ITEMS name."""
    import fcntl  # Linux only; the Windows app is winapp.py
    # GNOME (Ubuntu's default) has no layer-shell, so go through X11/XWayland there
    x11 = ("GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
           or os.environ.get("XDG_SESSION_TYPE") == "x11" or "SANTA_X11" in os.environ)
    if x11:
        os.environ["GDK_BACKEND"] = "x11"
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk
    if not x11:
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell

    lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "santa-peek.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    with tempfile.TemporaryDirectory() as folder:
        settings, show = planned_show(what)
        total = show_length(show)
        path = make_soundtrack(folder, show)
        cursor = [(0, 0), 0.0]  # position, last poll time
        if x11:  # a popup is unmanaged: no frame, stays above, never takes focus
            win = Gtk.Window(type=Gtk.WindowType.POPUP)
            display = Gdk.Display.get_default()
            area = (display.get_primary_monitor() or display.get_monitor(0)).get_geometry()
            win.move(area.x, area.y)
            win.resize(area.width, area.height)
            win.set_keep_above(True)
        else:
            win = Gtk.Window()
            GtkLayerShell.init_for_window(win)
            GtkLayerShell.set_layer(win, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_exclusive_zone(win, -1)
            for edge in (GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT,
                         GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM):
                GtkLayerShell.set_anchor(win, edge, True)
        win.set_app_paintable(True)
        win.set_visual(win.get_screen().get_rgba_visual())

        start, music = time.monotonic(), []

        def draw(widget, c):
            w, h = widget.get_allocated_width(), widget.get_allocated_height()
            art = scene(math.ceil(w / PX), math.ceil(h / PX), time.monotonic() - start, show, cursor[0])
            c.set_operator(cairo.OPERATOR_SOURCE)
            c.scale(PX, PX)
            c.set_source_surface(art, 0, 0)
            c.get_source().set_filter(cairo.FILTER_NEAREST)
            c.paint()
            return True

        def tick():
            t = time.monotonic() - start
            if t >= MUSIC_AT and not music and settings["sound"]:
                music.append(subprocess.Popen(["pw-play", path]))
            if t - cursor[1] > 0.1:
                cursor[:] = cursor_position(cursor[0]), t
            if t >= total:
                Gtk.main_quit()
                return False
            win.queue_draw()
            return True

        win.connect("draw", draw)
        win.show_all()
        win.input_shape_combine_region(cairo.Region())  # clicks pass through
        GLib.timeout_add(33, tick)
        Gtk.main()
        for p in music:
            p.terminate()
            p.wait()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--png":
        # one picture with every kind of segment
        art = cairo.ImageSurface(cairo.FORMAT_ARGB32, 640, 360)
        a = cairo.Context(art)
        for name, at, args in (("walk", 2.0, (False,)), ("sleep", 14.0, (True,)), ("kiss", 3.0, (True,))):
            a.set_source_surface(scene(640, 360, INTRO + at, [(name, 30.0, args)], (320, 180)))
            a.paint()
        big = cairo.ImageSurface(cairo.FORMAT_ARGB32, 640 * PX, 360 * PX)
        c = cairo.Context(big)
        c.set_source_rgb(0.07, 0.09, 0.16)
        c.paint()
        c.scale(PX, PX)
        c.set_source_surface(art, 0, 0)
        c.get_source().set_filter(cairo.FILTER_NEAREST)
        c.paint()
        big.write_to_png(sys.argv[2])
    elif len(sys.argv) == 1 or sys.argv[1] in (*ITEMS, "full", "random"):
        run(*sys.argv[1:2])
    else:
        sys.exit(__doc__)
