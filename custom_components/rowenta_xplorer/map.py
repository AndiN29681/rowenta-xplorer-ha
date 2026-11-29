"""Decode and render X-plorer map files. Standard library only.

The X-plorer Serie 95 (product i7su4oixgmuxz2cc) stores two JSON files on Tuya's
cloud storage (<prefix>/layout/lay.bin and <prefix>/route/rou.bin):

lay.bin  {"infoType": 20002, "data": {
            "width", "height", "resolution" (m/px), "x_min", "y_min" (m),
            "map": base64(LZ4 block of width*height bytes, row 0 = y_min),
            "chargeHandlePos": [x, y] (mm), "area": [{"active": "forbid",
            "vertexs": [[x, y], ...] (mm)}, ...], "mapId", ...}}
          pixel values: 127 unknown/outside, 0 wall, 1..n room id, 255 obstacle
rou.bin  {"infoType": 21011, "data": {"posArray": [[x, y], ...] (mm), ...}}

Determined empirically from a real device: 1735 of 1740 route points fall on
room pixels with this interpretation.
"""

from __future__ import annotations

import base64
import json
import struct
import zlib
from dataclasses import dataclass, field


class MapError(Exception):
    pass


# ── LZ4 block format ───────────────────────────────────────

def lz4_block_decompress(src: bytes, max_out: int | None = None) -> bytes:
    out = bytearray()
    i, n = 0, len(src)
    while i < n:
        token = src[i]
        i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        out += src[i:i + lit]
        i += lit
        if i >= n:
            break  # last sequence carries literals only
        offset = src[i] | (src[i + 1] << 8)
        i += 2
        if offset == 0 or offset > len(out):
            raise MapError("invalid LZ4 offset")
        mlen = token & 0x0F
        if mlen == 15:
            while True:
                b = src[i]
                i += 1
                mlen += b
                if b != 255:
                    break
        mlen += 4
        start = len(out) - offset
        if offset >= mlen:
            out += out[start:start + mlen]
        else:  # overlapping match
            for k in range(mlen):
                out.append(out[start + k])
        if max_out is not None and len(out) > max_out:
            raise MapError("LZ4 output larger than expected")
    return bytes(out)


# ── Model ──────────────────────────────────────────────────

PX_UNKNOWN = 127
PX_WALL = 0
PX_OBSTACLE = 255


@dataclass
class MapData:
    map_id: int
    width: int
    height: int
    resolution: float          # metres per pixel
    x_min: float               # metres
    y_min: float               # metres
    pixels: bytes              # row 0 = y_min
    dock: tuple[float, float] | None = None              # mm
    forbidden: list[list[tuple[float, float]]] = field(default_factory=list)  # mm
    route: list[tuple[float, float]] = field(default_factory=list)            # mm

    @property
    def room_ids(self) -> list[int]:
        return sorted({v for v in set(self.pixels) if 0 < v < PX_UNKNOWN})

    def to_px(self, x_mm: float, y_mm: float) -> tuple[float, float]:
        """World (mm) → image pixel, with north (y up) at the top."""
        px = (x_mm / 1000.0 - self.x_min) / self.resolution
        py = (y_mm / 1000.0 - self.y_min) / self.resolution
        return px, self.height - 1 - py


def _payload(raw: bytes | str | dict) -> dict:
    obj = raw if isinstance(raw, dict) else json.loads(raw)
    return obj.get("data", obj)


def decode_layout(raw: bytes | str | dict) -> MapData:
    try:
        d = _payload(raw)
        w, h = int(d["width"]), int(d["height"])
        comp = base64.b64decode(d["map"])
    except (ValueError, KeyError, TypeError) as err:
        raise MapError(f"unexpected layout format: {err}") from err
    pixels = lz4_block_decompress(comp, w * h + 1024)
    if len(pixels) < w * h:
        raise MapError(f"pixel count mismatch: {len(pixels)} < {w * h}")
    dock = d.get("chargeHandlePos")
    forbidden = [
        [(float(x), float(y)) for x, y in a.get("vertexs", [])]
        for a in d.get("area", [])
        if a.get("active") == "forbid" and len(a.get("vertexs", [])) >= 3
    ]
    return MapData(
        map_id=int(d.get("mapId", 0)),
        width=w,
        height=h,
        resolution=float(d["resolution"]),
        x_min=float(d["x_min"]),
        y_min=float(d["y_min"]),
        pixels=pixels[: w * h],
        dock=(float(dock[0]), float(dock[1])) if dock else None,
        forbidden=forbidden,
    )


def decode_route(raw: bytes | str | dict) -> list[tuple[float, float]]:
    try:
        d = _payload(raw)
        return [(float(x), float(y)) for x, y in d.get("posArray", [])]
    except (ValueError, TypeError) as err:
        raise MapError(f"unexpected route format: {err}") from err


# ── Rendering (PNG via zlib, no Pillow) ─────────────────────

WALL = (70, 74, 82, 255)
OBSTACLE = (40, 40, 40, 255)
ROUTE = (255, 255, 255, 200)
DOCK = (230, 50, 50, 255)
ROBOT = (25, 118, 210, 255)
FORBID = (229, 57, 53, 255)
ROOM_COLORS = [
    (129, 199, 132), (100, 181, 246), (255, 183, 77), (186, 104, 200),
    (77, 208, 225), (255, 138, 101), (174, 213, 129), (240, 98, 146),
    (161, 136, 127), (144, 164, 174),
]


def _png(width: int, height: int, rows: list[bytearray]) -> bytes:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        c = struct.pack(">I", len(payload)) + tag + payload
        return c + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6))
            + chunk(b"IEND", b""))


def _color(v: int) -> bytes | None:
    if v == PX_UNKNOWN:
        return None
    if v == PX_WALL:
        return bytes(WALL)
    if v == PX_OBSTACLE:
        return bytes(OBSTACLE)
    return bytes((*ROOM_COLORS[(v - 1) % len(ROOM_COLORS)], 255))


def render_png(m: MapData, scale: int = 2, show_route: bool = True,
               show_forbidden: bool = True, show_room_ids: bool = True) -> bytes:
    w, h = m.width, m.height
    W, H = w * scale, h * scale
    lut = {v: _color(v) for v in set(m.pixels)}
    rows: list[bytearray] = []
    for src_y in range(h - 1, -1, -1):            # flip: north up
        line = bytearray(W * 4)
        base = src_y * w
        for x in range(w):
            c = lut[m.pixels[base + x]]
            if c is not None:
                line[x * scale * 4:(x + 1) * scale * 4] = c * scale
        for _ in range(scale):
            rows.append(bytearray(line))

    def plot(x: int, y: int, color: tuple, size: int = 1) -> None:
        c = bytes(color)
        for dy in range(-(size // 2), size - size // 2):
            yy = y + dy
            if not 0 <= yy < H:
                continue
            for dx in range(-(size // 2), size - size // 2):
                xx = x + dx
                if 0 <= xx < W:
                    rows[yy][xx * 4:xx * 4 + 4] = c

    def line(p0: tuple[int, int], p1: tuple[int, int], color: tuple, size: int = 1) -> None:
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            plot(x0, y0, color, size)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def to_canvas(p: tuple[float, float]) -> tuple[int, int]:
        px, py = m.to_px(*p)
        return int(px * scale + scale / 2), int(py * scale + scale / 2)

    if show_forbidden:
        for poly in m.forbidden:
            pts = [to_canvas(p) for p in poly]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                line(a, b, FORBID, 2)

    if show_route and m.route:
        pts = [to_canvas(p) for p in m.route]
        for a, b in zip(pts, pts[1:]):
            line(a, b, ROUTE)
        plot(*pts[-1], ROBOT, size=4 * scale)

    if m.dock:
        plot(*to_canvas(m.dock), DOCK, size=4 * scale)

    if show_room_ids:
        for rid, (cx, cy) in room_label_positions(m).items():
            _draw_text(plot, str(rid), cx * scale, cy * scale, max(3, scale * 2))

    return _png(W, H, rows)


def room_label_positions(m: MapData) -> dict[int, tuple[int, int]]:
    """A pixel inside each room (flipped image coords), near its centre."""
    acc: dict[int, list[int]] = {}
    w, h = m.width, m.height
    for i, v in enumerate(m.pixels):
        if 0 < v < PX_UNKNOWN:
            a = acc.setdefault(v, [0, 0, 0])
            a[0] += i % w
            a[1] += i // w
            a[2] += 1
    out = {}
    for rid, (sx, sy, n) in acc.items():
        if n < 50:  # skip tiny fragments
            continue
        cx, cy = sx // n, sy // n
        if m.pixels[cy * w + cx] != rid:  # centroid outside (L-shaped room) → nearest own pixel
            best = min(
                (i for i, v in enumerate(m.pixels) if v == rid),
                key=lambda i: (i % w - cx) ** 2 + (i // w - cy) ** 2,
            )
            cx, cy = best % w, best // w
        out[rid] = (cx, h - 1 - cy)
    return out


_FONT = {  # 3x5 digits
    "0": ("111", "101", "101", "101", "111"), "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"), "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"), "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "111"),
}


def _draw_text(plot, text: str, cx: int, cy: int, px: int) -> None:
    width = (len(text) * 4 - 1) * px
    x0, y0 = cx - width // 2, cy - (5 * px) // 2
    for outline, color in ((True, (255, 255, 255, 255)), (False, (20, 20, 20, 255))):
        for n, ch in enumerate(text):
            for r, line in enumerate(_FONT.get(ch, ())):
                for c, bit in enumerate(line):
                    if bit != "1":
                        continue
                    x = x0 + (n * 4 + c) * px + px // 2
                    y = y0 + r * px + px // 2
                    plot(x, y, color, px + (2 if outline else 0))
