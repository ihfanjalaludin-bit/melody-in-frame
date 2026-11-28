#!/usr/bin/env python3
"""Melody in Frame - a framed card for one SYMPHONY Prelude melody.

Renders a single 1024x1024 PNG showing the owner's personal eight-note
Prelude melody on a five-line staff, with the note names, the rhythm of
each note, and the owner's Melody No. (their Prelude Pass number).

Pure Python 3 standard library: the PNG encoder, the TrueType parser
and the glyph rasterizer are all implemented in this file. The two
DejaVu fonts it draws with are vendored in ./fonts next to this file
and are loaded relative to this file, never from a system path.
"""

import math
import os
import struct
import sys
import zlib

# ---------------------------------------------------------------- data

# The owner's eight Prelude notes, in order, with durations in beats.
MELODY = [
    ("D5", 1.0),
    ("C4", 0.5),
    ("G4", 1.0),
    ("E5", 0.5),
    ("E5", 1.0),
    ("A5", 0.5),
    ("A5", 0.5),
    ("A5", 0.5),
]
MELODY_NO = 451

# Diatonic step of each note name, counted in half-spaces above the
# bottom line of the treble staff (that bottom line is E4 = step 0).
NOTE_STEP = {
    "C4": -2, "D4": -1, "E4": 0, "F4": 1, "G4": 2, "A4": 3, "B4": 4,
    "C5": 5, "D5": 6, "E5": 7, "F5": 8, "G5": 9, "A5": 10,
}

# Palette: deep navy room, warm parchment card, ink, brass accents.
COL_BG_TOP = (13, 20, 38)
COL_BG_BOT = (30, 45, 74)
COL_CARD = (248, 243, 230)
COL_CARD_EDGE = (176, 141, 62)
COL_INK = (26, 32, 44)
COL_NAVY = (20, 48, 84)
COL_GOLD = (146, 110, 30)
COL_GRAY = (96, 104, 116)
COL_STAFF = (52, 58, 70)
COL_SHADOW = (6, 9, 17)

SIZE = 1024          # final image is SIZE x SIZE pixels
SS = 2               # supersampling factor for anti-aliasing

# ------------------------------------------------------------ png out


def write_png(path, width, height, rgb):
    """Write an RGB bytearray as a PNG file (filter 0 rows, zlib)."""
    stride = width * 3
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)

# ------------------------------------------------------------- canvas


class Canvas:
    """An RGB raster at SS times the final resolution.

    All drawing coordinates are given in final-image pixels and are
    scaled by SS internally; edges come out anti-aliased when the
    raster is downsampled at the end.
    """

    def __init__(self):
        self.w = SIZE * SS
        self.h = SIZE * SS
        self.px = bytearray(self.w * self.h * 3)

    def _set(self, x, y, color):
        i = (y * self.w + x) * 3
        self.px[i] = color[0]
        self.px[i + 1] = color[1]
        self.px[i + 2] = color[2]

    def blend(self, x, y, color, alpha):
        """Blend color over the pixel at SS coordinates (x, y)."""
        if alpha <= 0.0 or x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 3
        inv = 1.0 - alpha
        self.px[i] = int(self.px[i] * inv + color[0] * alpha + 0.5)
        self.px[i + 1] = int(self.px[i + 1] * inv + color[1] * alpha + 0.5)
        self.px[i + 2] = int(self.px[i + 2] * inv + color[2] * alpha + 0.5)

    def fill_rect(self, x0, y0, x1, y1, color):
        ax, ay = int(x0 * SS), int(y0 * SS)
        bx, by = int(x1 * SS), int(y1 * SS)
        ax, ay = max(ax, 0), max(ay, 0)
        bx, by = min(bx, self.w), min(by, self.h)
        if bx <= ax or by <= ay:
            return
        row = bytes(color) * (bx - ax)
        for y in range(ay, by):
            i = (y * self.w + ax) * 3
            self.px[i:i + len(row)] = row

    def fill_polygon(self, pts, color):
        """Scanline-fill a polygon given in final-image coordinates."""
        sp = [(x * SS, y * SS) for (x, y) in pts]
        ys = [p[1] for p in sp]
        y_lo = max(int(math.floor(min(ys))), 0)
        y_hi = min(int(math.ceil(max(ys))), self.h)
        n = len(sp)
        for y in range(y_lo, y_hi):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1 = sp[i]
                x2, y2 = sp[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                a = max(int(math.ceil(xs[k] - 0.5)), 0)
                b = min(int(math.ceil(xs[k + 1] - 0.5)), self.w)
                if b > a:
                    row = bytes(color) * (b - a)
                    i = (y * self.w + a) * 3
                    self.px[i:i + len(row)] = row

    def fill_circle(self, cx, cy, r, color):
        self.fill_ellipse(cx, cy, r, r, color)

    def fill_ellipse(self, cx, cy, rx, ry, color, angle_deg=0.0):
        """Fill an ellipse, optionally rotated, per-pixel tested."""
        ang = math.radians(angle_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        reach = max(rx, ry)
        x0 = max(int((cx - reach) * SS), 0)
        x1 = min(int((cx + reach) * SS) + 1, self.w)
        y0 = max(int((cy - reach) * SS), 0)
        y1 = min(int((cy + reach) * SS) + 1, self.h)
        for yy in range(y0, y1):
            dy = (yy + 0.5) / SS - cy
            for xx in range(x0, x1):
                dx = (xx + 0.5) / SS - cx
                u = dx * ca + dy * sa
                v = -dx * sa + dy * ca
                if (u * u) / (rx * rx) + (v * v) / (ry * ry) <= 1.0:
                    self._set(xx, yy, color)

    def draw_line(self, x0, y0, x1, y1, width, color):
        """A thick line with round caps, built from a quad + circles."""
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln == 0:
            self.fill_circle(x0, y0, width / 2.0, color)
            return
        nx, ny = -dy / ln * width / 2.0, dx / ln * width / 2.0
        self.fill_polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                           (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
        self.fill_circle(x0, y0, width / 2.0, color)
        self.fill_circle(x1, y1, width / 2.0, color)

    def stroke_path(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.draw_line(pts[i][0], pts[i][1],
                           pts[i + 1][0], pts[i + 1][1], width, color)

    def fill_rounded_rect(self, x0, y0, x1, y1, r, color):
        self.fill_rect(x0 + r, y0, x1 - r, y1, color)
        self.fill_rect(x0, y0 + r, x0 + r, y1 - r, color)
        self.fill_rect(x1 - r, y0 + r, x1, y1 - r, color)
        for (cx, cy) in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                         (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.fill_circle(cx, cy, r, color)

    def downsample(self):
        """Box-filter the SS raster down to SIZE x SIZE RGB bytes."""
        out = bytearray(SIZE * SIZE * 3)
        w = self.w
        for y in range(SIZE):
            rows = (self.px[(2 * y) * w * 3:(2 * y + 1) * w * 3],
                    self.px[(2 * y + 1) * w * 3:(2 * y + 2) * w * 3])
            base = y * SIZE * 3
            for x in range(SIZE):
                i0 = x * 6
                o = base + x * 3
                for c in range(3):
                    s = (rows[0][i0 + c] + rows[0][i0 + 3 + c]
                         + rows[1][i0 + c] + rows[1][i0 + 3 + c])
                    out[o + c] = (s + 2) // 4
        return out

# ------------------------------------------------------ truetype font


def _u16(buf, off):
    return struct.unpack_from(">H", buf, off)[0]


def _i16(buf, off):
    return struct.unpack_from(">h", buf, off)[0]


def _u32(buf, off):
    return struct.unpack_from(">I", buf, off)[0]


class Font:
    """A minimal TrueType renderer: cmap, glyf outlines, hmtx metrics.

    Glyphs are flattened to polygons and rasterized with 4x vertical
    sub-sampling plus exact horizontal span coverage, which gives
    smooth text without any external library.
    """

    def __init__(self, path):
        with open(path, "rb") as fh:
            self.data = fh.read()
        d = self.data
        num = _u16(d, 4)
        self.tables = {}
        for i in range(num):
            off = 12 + i * 16
            tag = d[off:off + 4].decode("latin-1")
            self.tables[tag] = (_u32(d, off + 8), _u32(d, off + 12))
        head = self.tables["head"][0]
        self.units_per_em = _u16(d, head + 18)
        self.loc_format = _i16(d, head + 50)
        maxp = self.tables["maxp"][0]
        self.num_glyphs = _u16(d, maxp + 4)
        hhea = self.tables["hhea"][0]
        self.num_h_metrics = _u16(d, hhea + 34)
        self._parse_cmap()
        self._cache = {}

    # -- cmap ------------------------------------------------------
    def _parse_cmap(self):
        d = self.data
        base = self.tables["cmap"][0]
        n = _u16(d, base + 2)
        self.cmap4 = None
        self.cmap12 = None
        for i in range(n):
            off = base + 8 + i * 8
            sub = base + _u32(d, off)
            fmt = _u16(d, sub)
            if fmt == 12 and self.cmap12 is None:
                self.cmap12 = sub
            elif fmt == 4 and self.cmap4 is None:
                self.cmap4 = sub

    def glyph_index(self, codepoint):
        d = self.data
        if self.cmap12 is not None:
            base = self.cmap12
            n = _u32(d, base + 12)
            lo, hi = 0, n - 1
            while lo <= hi:
                mid = (lo + hi) // 2
                off = base + 16 + mid * 12
                start, end = _u32(d, off), _u32(d, off + 4)
                if codepoint < start:
                    hi = mid - 1
                elif codepoint > end:
                    lo = mid + 1
                else:
                    return _u32(d, off + 8) + (codepoint - start)
            return 0
        if self.cmap4 is not None:
            base = self.cmap4
            seg_x2 = _u16(d, base + 6)
            segs = seg_x2 // 2
            end_base = base + 14
            start_base = end_base + seg_x2 + 2
            delta_base = start_base + seg_x2
            range_base = delta_base + seg_x2
            for s in range(segs):
                end = _u16(d, end_base + s * 2)
                if codepoint <= end:
                    start = _u16(d, start_base + s * 2)
                    if codepoint < start:
                        return 0
                    delta = _i16(d, delta_base + s * 2)
                    ro = _u16(d, range_base + s * 2)
                    if ro == 0:
                        return (codepoint + delta) & 0xFFFF
                    addr = range_base + s * 2 + ro
                    addr += (codepoint - start) * 2
                    gid = _u16(d, addr)
                    if gid:
                        gid = (gid + delta) & 0xFFFF
                    return gid
            return 0
        return 0

    # -- metrics ---------------------------------------------------
    def advance(self, gid):
        d = self.data
        base = self.tables["hmtx"][0]
        if gid >= self.num_h_metrics:
            gid = self.num_h_metrics - 1
        return _u16(d, base + gid * 4)

    # -- outlines --------------------------------------------------
    def _glyph_offset(self, gid):
        d = self.data
        base = self.tables["loca"][0]
        if self.loc_format == 0:
            return _u16(d, base + gid * 2) * 2, _u16(d, base + gid * 2 + 2) * 2
        return _u32(d, base + gid * 4), _u32(d, base + gid * 4 + 4)

    def outline(self, gid, depth=0):
        """Return a list of contours; each contour is a list of
        (x, y, on_curve) points in font units."""
        d = self.data
        start, end = self._glyph_offset(gid)
        if start == end or depth > 4:
            return []
        base = self.tables["glyf"][0] + start
        contours = _i16(d, base)
        if contours >= 0:
            return self._simple_outline(base, contours)
        return self._composite_outline(base, depth)

    def _simple_outline(self, base, n_contours):
        d = self.data
        ends = [_u16(d, base + 10 + i * 2) for i in range(n_contours)]
        total = ends[-1] + 1 if ends else 0
        off = base + 10 + n_contours * 2
        instr_len = _u16(d, off)
        off += 2 + instr_len
        flags = []
        while len(flags) < total:
            f = d[off]
            off += 1
            flags.append(f)
            if f & 0x08:
                rep = d[off]
                off += 1
                flags.extend([f] * rep)
        xs = []
        x = 0
        for f in flags:
            if f & 0x02:
                step = d[off]
                off += 1
                x += step if (f & 0x10) else -step
            elif not (f & 0x10):
                x += _i16(d, off)
                off += 2
            xs.append(x)
        ys = []
        y = 0
        for f in flags:
            if f & 0x04:
                step = d[off]
                off += 1
                y += step if (f & 0x20) else -step
            elif not (f & 0x20):
                y += _i16(d, off)
                off += 2
            ys.append(y)
        out = []
        pos = 0
        for end in ends:
            pts = []
            for i in range(pos, end + 1):
                pts.append((xs[i], ys[i], bool(flags[i] & 0x01)))
            out.append(pts)
            pos = end + 1
        return out

    def _composite_outline(self, base, depth):
        d = self.data
        off = base + 10
        out = []
        while True:
            flags = _u16(d, off)
            comp_gid = _u16(d, off + 2)
            off += 4
            if flags & 0x0001:
                a1, a2 = _i16(d, off), _i16(d, off + 2)
                off += 4
            else:
                a1 = struct.unpack_from(">b", d, off)[0]
                a2 = struct.unpack_from(">b", d, off + 1)[0]
                off += 2
            dx, dy = (a1, a2) if (flags & 0x0002) else (0, 0)
            sx = sy = 1.0
            if flags & 0x0008:
                sx = sy = _i16(d, off) / 16384.0
                off += 2
            elif flags & 0x0040:
                sx = _i16(d, off) / 16384.0
                sy = _i16(d, off + 2) / 16384.0
                off += 4
            elif flags & 0x0080:
                off += 8
            for contour in self.outline(comp_gid, depth + 1):
                moved = [(x * sx + dx, y * sy + dy, on)
                         for (x, y, on) in contour]
                out.append(moved)
            if not (flags & 0x0020):
                break
        return out

    # -- flattening + raster ---------------------------------------
    @staticmethod
    def _flatten(contours, scale):
        polys = []
        for pts in contours:
            if not pts:
                continue
            # Walk the contour, inserting implied on-curve points
            # midway between consecutive off-curve points.
            seq = []
            n = len(pts)
            start = None
            for i in range(n):
                x, y, on = pts[i]
                px, py, pon = pts[i - 1]
                if not on and not pon:
                    seq.append(((x + px) / 2.0, (y + py) / 2.0, True))
                seq.append((x, y, on))
            for i in range(len(seq)):
                if seq[i][2]:
                    start = i
                    break
            if start is None:
                continue
            poly = []
            cur = None
            i = 0
            while i <= len(seq):
                x, y, on = seq[(start + i) % len(seq)]
                if on:
                    if cur is None:
                        poly.append((x * scale, -y * scale))
                    else:
                        cx, cy = cur
                        ex, ey = x * scale, -y * scale
                        steps = 10
                        sx0, sy0 = poly[-1]
                        for s in range(1, steps + 1):
                            t = s / steps
                            mx = (1 - t) ** 2 * sx0 + 2 * (1 - t) * t * cx \
                                + t * t * ex
                            my = (1 - t) ** 2 * sy0 + 2 * (1 - t) * t * cy \
                                + t * t * ey
                            poly.append((mx, my))
                        cur = None
                    i += 1
                else:
                    cur = (x * scale, -y * scale)
                    i += 1
                    # If the contour ends on an off-curve point, the
                    # loop wraps and closes through the start point.
                    if i == len(seq):
                        ex, ey = seq[start][0] * scale, -seq[start][1] * scale
                        steps = 10
                        sx0, sy0 = poly[-1]
                        for s in range(1, steps + 1):
                            t = s / steps
                            mx = (1 - t) ** 2 * sx0 + 2 * (1 - t) * t * cur[0] \
                                + t * t * ex
                            my = (1 - t) ** 2 * sy0 + 2 * (1 - t) * t * cur[1] \
                                + t * t * ey
                            poly.append((mx, my))
                        cur = None
            if len(poly) >= 3:
                polys.append(poly)
        return polys

    def raster(self, ch, size_px):
        """Rasterize one character at size_px (SS-resolution pixels).

        Returns (coverage bytearray, width, height, left_bearing,
        top_above_baseline) in SS-resolution pixels.
        """
        key = (ch, size_px)
        if key in self._cache:
            return self._cache[key]
        gid = self.glyph_index(ord(ch))
        scale = size_px / self.units_per_em
        polys = self._flatten(self.outline(gid), scale)
        if not polys:
            result = (bytearray(), 0, 0, 0, 0)
            self._cache[key] = result
            return result
        xs = [p[0] for poly in polys for p in poly]
        ys = [p[1] for poly in polys for p in poly]
        x0 = int(math.floor(min(xs)))
        x1 = int(math.ceil(max(xs)))
        y0 = int(math.floor(min(ys)))
        y1 = int(math.ceil(max(ys)))
        w = max(x1 - x0, 0)
        h = max(y1 - y0, 0)
        cov = bytearray(w * h)
        sub = 4
        for row in range(h):
            for s in range(sub):
                yc = y0 + row + (s + 0.5) / sub
                hits = []
                for poly in polys:
                    m = len(poly)
                    for i in range(m):
                        ax, ay = poly[i]
                        bx, by = poly[(i + 1) % m]
                        if (ay <= yc < by) or (by <= yc < ay):
                            hits.append(ax + (yc - ay) * (bx - ax)
                                        / (by - ay))
                hits.sort()
                for k in range(0, len(hits) - 1, 2):
                    a = max(hits[k], x0)
                    b = min(hits[k + 1], x0 + w)
                    if b <= a:
                        continue
                    first = int(math.floor(a))
                    last = int(math.ceil(b)) - 1
                    for xx in range(first, last + 1):
                        overlap = min(b, xx + 1) - max(a, xx)
                        if overlap > 0:
                            idx = row * w + (xx - x0)
                            cov[idx] = min(255, cov[idx]
                                           + int(overlap * 255 / sub + 0.5))
        result = (cov, w, h, x0, -y0)
        self._cache[key] = result
        return result

    # -- text ------------------------------------------------------
    def text_width(self, text, size, spacing=0.0):
        """Width in final-image pixels of text at the given size."""
        scale = size / self.units_per_em
        total = 0.0
        for ch in text:
            total += self.advance(self.glyph_index(ord(ch))) * scale
        if spacing and len(text) > 1:
            total += spacing * (len(text) - 1)
        return total

    def draw_text(self, canvas, x, y_base, text, size, color,
                  align="left", spacing=0.0):
        """Draw text; (x, y_base) is the baseline start in final px."""
        size_px = size * SS
        width = self.text_width(text, size, spacing)
        if align == "center":
            x -= width / 2.0
        elif align == "right":
            x -= width
        scale = size_px / self.units_per_em
        pen = x * SS
        base = y_base * SS
        for ch in text:
            gid = self.glyph_index(ord(ch))
            cov, w, h, left, top = self.raster(ch, size_px)
            if w and h:
                ox = int(round(pen)) + left
                oy = int(round(base)) - top
                for row in range(h):
                    yy = oy + row
                    if yy < 0 or yy >= canvas.h:
                        continue
                    src = cov[row * w:(row + 1) * w]
                    for col in range(w):
                        a = src[col]
                        if a:
                            canvas.blend(ox + col, yy, color, a / 255.0)
            pen += self.advance(gid) * scale + spacing * SS
        return width

# ------------------------------------------------------------- scene

BASE = os.path.dirname(os.path.abspath(__file__))
HALF = 15.0            # staff half-space (one diatonic step), final px
STAFF_LEFT = 178.0
STAFF_RIGHT = 884.0
STAFF_TOP = 606.0      # y of the top staff line (F5)


def staff_y(step):
    return STAFF_TOP + (8 - step) * HALF


def fit_size(font, text, start, max_width, spacing=0.0):
    size = start
    while size > 10 and font.text_width(text, size, spacing) > max_width:
        size -= 2
    return size


def draw_background(cv):
    for y in range(SIZE):
        t = y / (SIZE - 1)
        color = tuple(int(COL_BG_TOP[c] + (COL_BG_BOT[c] - COL_BG_TOP[c]) * t)
                      for c in range(3))
        cv.fill_rect(0, y, SIZE, y + 1, color)


def draw_card(cv):
    cv.fill_rounded_rect(58, 68, 990, 994, 30, COL_SHADOW)
    cv.fill_rounded_rect(46, 46, 978, 978, 30, COL_CARD_EDGE)
    cv.fill_rounded_rect(50, 50, 974, 974, 27, COL_CARD)
    cv.fill_rounded_rect(64, 64, 960, 960, 20, (203, 178, 108))
    cv.fill_rounded_rect(66, 66, 958, 958, 19, COL_CARD)


def draw_header(cv, regular, bold):
    regular.draw_text(cv, 512, 140, "SYMPHONY · PRELUDE", 29,
                      COL_GOLD, align="center", spacing=7)
    size = fit_size(bold, "Your Melody", 94, 700)
    bold.draw_text(cv, 512, 238, "Your Melody", size, COL_NAVY,
                   align="center")
    cv.fill_rect(322, 266, 702, 269.5, COL_GOLD)
    cv.fill_polygon([(512, 256), (524, 268), (512, 280), (500, 268)],
                    COL_GOLD)
    label = "Melody No. %d" % MELODY_NO
    size = fit_size(bold, label, 104, 800)
    bold.draw_text(cv, 512, 378, label, size, COL_NAVY, align="center")
    small = "the eight notes of Prelude Pass No. %d" % MELODY_NO
    regular.draw_text(cv, 512, 424, small, 24, COL_GRAY, align="center")
    # A small brass ornament resting between header and staff.
    cv.fill_rect(402, 499, 490, 501.5, COL_GOLD)
    cv.fill_rect(534, 499, 622, 501.5, COL_GOLD)
    cv.fill_polygon([(512, 490), (522, 500), (512, 510), (502, 500)],
                    COL_GOLD)


def draw_clef(cv):
    """A stylised treble clef: spiral around the G line, a rising
    stroke through the staff and a curling tail below it."""
    cx = 208.0
    cy = staff_y(2)                       # the G4 line
    pts = []
    turns = 52
    for i in range(turns + 1):
        t = i / turns
        ang = math.radians(160 + 560 * t)
        r = 23 - 14 * t
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang) * 1.12))
    cv.stroke_path(pts, 4.8, COL_INK)
    rise = [(cx + 2, cy - 4), (cx - 1, cy - 44), (cx, cy - 82),
            (cx + 3, cy - 108), (cx + 9, cy - 122), (cx + 16, cy - 124)]
    cv.stroke_path(rise, 4.8, COL_INK)
    tail = [(cx + 1, cy + 16), (cx, cy + 42), (cx - 3, cy + 60),
            (cx - 11, cy + 68), (cx - 19, cy + 63), (cx - 21, cy + 53)]
    cv.stroke_path(tail, 4.8, COL_INK)


def quad_points(p0, p1, p2, steps=12):
    pts = []
    for s in range(steps + 1):
        t = s / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def draw_flag(cv, sx, sy, down):
    """One eighth-note flag hanging from a stem end at (sx, sy)."""
    s = 1 if down else -1
    outer = quad_points((sx, sy), (sx + 30, sy + 3 * s),
                        (sx + 25, sy + 38 * s))
    inner = quad_points((sx + 25, sy + 38 * s), (sx + 9, sy + 26 * s),
                        (sx, sy + 24 * s))
    cv.fill_polygon(outer + inner, COL_INK)


def draw_note(cv, x, name, beats, stem_to=None, beamed=False):
    y = staff_y(NOTE_STEP[name])
    step = NOTE_STEP[name]
    # Ledger lines: one at every line-step from the staff's edge out
    # to the note's own step, only when the note sits outside.
    if step > 8:
        s = 10
        while s <= step:
            ly = staff_y(s)
            cv.fill_rect(x - 31, ly - 1.2, x + 31, ly + 1.2, COL_STAFF)
            s += 2
    elif step < 0:
        s = -2
        while s >= step:
            ly = staff_y(s)
            cv.fill_rect(x - 31, ly - 1.2, x + 31, ly + 1.2, COL_STAFF)
            s -= 2
    stem_up = step < 4
    if stem_up:
        top = y - 100 if stem_to is None else stem_to
        cv.fill_rect(x + 13.4, top, x + 16.6, y - 1, COL_INK)
        if beats == 0.5 and not beamed:
            draw_flag(cv, x + 15, top, down=False)
    else:
        bot = y + 100 if stem_to is None else stem_to
        cv.fill_rect(x - 16.6, y + 1, x - 13.4, bot, COL_INK)
        if beats == 0.5 and not beamed:
            draw_flag(cv, x - 15, bot, down=True)
    cv.fill_ellipse(x, y, 16.5, 11.5, COL_INK, angle_deg=-20)


def draw_staff(cv, bold, regular):
    for i in range(5):
        y = STAFF_TOP + i * 2 * HALF
        cv.fill_rect(STAFF_LEFT, y - 1.2, STAFF_RIGHT, y + 1.2, COL_STAFF)
    # Opening barline in brass, closing double bar at the right.
    cv.fill_rect(STAFF_LEFT, STAFF_TOP, STAFF_LEFT + 3, staff_y(0),
                 COL_CARD_EDGE)
    cv.fill_rect(STAFF_RIGHT - 9, STAFF_TOP, STAFF_RIGHT - 6.5,
                 staff_y(0), COL_STAFF)
    cv.fill_rect(STAFF_RIGHT - 4.5, STAFF_TOP, STAFF_RIGHT, staff_y(0),
                 COL_STAFF)
    draw_clef(cv)
    xs = [262 + i * 84 for i in range(8)]
    beam_y = staff_y(10) + 106
    for i, (name, beats) in enumerate(MELODY):
        if i >= 5:
            draw_note(cv, xs[i], name, beats, stem_to=beam_y, beamed=True)
        else:
            draw_note(cv, xs[i], name, beats)
    # The beam joining the three closing eighth notes (all A5).
    cv.fill_polygon([(xs[5] - 17.5, beam_y - 13), (xs[7] - 12.5, beam_y - 13),
                     (xs[7] - 12.5, beam_y), (xs[5] - 17.5, beam_y)],
                    COL_INK)
    for i, (name, beats) in enumerate(MELODY):
        bold.draw_text(cv, xs[i], 842, name, 31, COL_INK, align="center")
        beat = "1 beat" if beats == 1.0 else "½ beat"
        regular.draw_text(cv, xs[i], 876, beat, 21, COL_GRAY,
                          align="center")
    return xs


def draw_footer(cv, regular):
    seq = " · ".join(name for (name, _b) in MELODY)
    regular.draw_text(cv, 512, 922, seq, 27, COL_NAVY, align="center")
    regular.draw_text(cv, 512, 954, "SYMPHONY · PRELUDE PASS No. %d"
                      % MELODY_NO, 19, COL_GRAY, align="center", spacing=2)


def render():
    cv = Canvas()
    draw_background(cv)
    draw_card(cv)
    regular = Font(os.path.join(BASE, "fonts", "DejaVuSans.ttf"))
    bold = Font(os.path.join(BASE, "fonts", "DejaVuSans-Bold.ttf"))
    draw_header(cv, regular, bold)
    draw_staff(cv, bold, regular)
    draw_footer(cv, regular)
    return cv.downsample()


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    rgb = render()
    write_png(os.path.join(out_dir, "entry.png"), SIZE, SIZE, rgb)
    return 0


if __name__ == "__main__":
    sys.exit(main())
