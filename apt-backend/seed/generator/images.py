"""Product images, all local: one drawing per product type, in varying colours and stamped with the product's key figure, so
neighbouring products look different. Drawn with the standard library only; photos that ship with the project are added to the
galleries of the types they show. Nothing is downloaded and no URL points outside the application."""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

PHOTOS = Path(__file__).resolve().parents[2] / "static" / "images"
SIZE = 500  # pixels; shapes are placed on a 100 x 100 grid
SCALE = SIZE // 100
INK, WHITE = (38, 50, 72), (255, 255, 255)
BACKGROUNDS = ((240, 244, 248), (253, 246, 236))  # one per view
COLOURS = (
    (232, 122, 38), (30, 120, 200), (36, 150, 100), (196, 52, 68), (126, 84, 190), (0, 140, 150),
    (214, 160, 20), (222, 92, 140), (90, 112, 134), (120, 150, 40), (158, 96, 62), (60, 76, 190),
)
_I, _A, _W = "ink", "accent", "white"


# ───────────── shapes: ("r", x, y, w, h, colour) box · ("c", cx, cy, radius, colour) disc · ("l", x1, y1, x2, y2, width, colour) line ─────────────
def R(x, y, w, h, c=_I): return ("r", x, y, w, h, c)
def C(x, y, radius, c=_I): return ("c", x, y, radius, c)
def L(x1, y1, x2, y2, width, c=_I): return ("l", x1, y1, x2, y2, width, c)


def _quad(rotor: int, body: tuple, hole: str = _A) -> list:
    corners = ((22, 20), (78, 20), (22, 62), (78, 62))
    return [L(22, 20, 78, 62, 5), L(78, 20, 22, 62, 5), *[C(x, y, rotor) for x, y in corners], *[C(x, y, 3, hole) for x, y in corners], *body]


def _pins(x: int, y: int, n: int, step: int, w: int = 3, h: int = 7) -> list:
    return [R(x + i * step, y, w, h, _A) for i in range(n)]


DRAWINGS: dict[str, list] = {
    "camdrone": _quad(11, [R(36, 30, 28, 22), C(50, 56, 9, _A), C(50, 56, 4)]),
    "fpv": [*_quad(13, [R(41, 26, 18, 30, _A), R(45, 18, 10, 10)]), L(56, 28, 70, 6, 2), C(70, 6, 3, _A)],
    "edu": [C(25, 24, 17), C(75, 24, 17), C(25, 60, 17), C(75, 60, 17), C(25, 24, 13, _W), C(75, 24, 13, _W), C(25, 60, 13, _W), C(75, 60, 13, _W),
            L(25, 24, 75, 60, 4), L(75, 24, 25, 60, 4), C(50, 42, 13, _A)],
    "agri": [*_quad(9, [R(34, 28, 32, 24, _A), R(40, 22, 20, 8)]), L(20, 68, 80, 68, 3), *[C(x, 74, 2, _A) for x in (24, 37, 50, 63, 76)]],
    "inspect": [*_quad(10, [R(38, 28, 24, 24)]), R(40, 54, 20, 16, _A), C(46, 62, 4), C(56, 62, 3, _W)],
    "kit": [R(12, 14, 76, 58), R(16, 18, 68, 50, _W), L(26, 26, 54, 56, 5, _A), L(54, 26, 26, 56, 5, _A), C(70, 30, 8), C(70, 52, 8), R(26, 60, 30, 4)],
    "motor": [R(30, 24, 40, 40), R(30, 30, 40, 6, _A), R(30, 52, 40, 6, _A), R(46, 8, 8, 16), R(24, 64, 52, 8), L(44, 72, 36, 80, 3, _A), L(56, 72, 64, 80, 3, _A)],
    "prop": [L(16, 20, 50, 42, 11, _A), L(50, 42, 84, 64, 11, _A), C(16, 20, 5, _A), C(84, 64, 5, _A), C(50, 42, 11), C(50, 42, 4, _W)],
    "esc": [R(28, 18, 44, 48), R(34, 26, 32, 16, _A), L(36, 66, 30, 80, 4), L(50, 66, 50, 80, 4), L(64, 66, 70, 80, 4), L(40, 18, 40, 6, 4, _A), L(60, 18, 60, 6, 4)],
    "fc": [R(22, 14, 56, 56), C(29, 21, 4, _W), C(71, 21, 4, _W), C(29, 63, 4, _W), C(71, 63, 4, _W), R(38, 30, 24, 24, _A), *_pins(36, 8, 6, 5, 2, 6), L(50, 36, 50, 48, 2, _W), L(44, 42, 56, 42, 2, _W)],
    "gps": [C(50, 40, 30), C(50, 40, 24, _W), R(36, 26, 28, 28, _A), C(50, 40, 5), L(50, 70, 50, 80, 6)],
    "gimbal": [R(46, 6, 8, 16), L(26, 22, 74, 22, 6), L(26, 22, 26, 52, 6), L(74, 22, 74, 40, 6), R(34, 36, 36, 30, _A), C(52, 51, 11), C(52, 51, 5, _W)],
    "frame": [L(18, 14, 82, 68, 7), L(82, 14, 18, 68, 7), C(18, 14, 8, _A), C(82, 14, 8, _A), C(18, 68, 8, _A), C(82, 68, 8, _A), R(36, 29, 28, 24), C(50, 41, 6, _W)],
    "gear": [L(36, 14, 20, 68, 6), L(64, 14, 80, 68, 6), L(10, 70, 36, 70, 6, _A), L(64, 70, 90, 70, 6, _A), R(28, 8, 44, 10), L(31, 34, 69, 34, 4)],
    "radio": [R(22, 24, 56, 46), C(36, 42, 9, _A), C(64, 42, 9, _A), C(36, 42, 3), C(64, 42, 3), R(34, 58, 32, 8, _W), L(50, 24, 50, 6, 4), C(50, 6, 4, _A)],
    "telemetry": [R(12, 36, 30, 28), R(58, 36, 30, 28), L(27, 36, 18, 12, 3), L(73, 36, 82, 12, 3), C(27, 50, 6, _A), C(73, 50, 6, _A), L(45, 48, 55, 48, 3, _A), L(46, 56, 54, 56, 3, _A)],
    "arduino": [R(14, 18, 72, 48, _A), R(8, 26, 14, 14), R(8, 50, 14, 10), R(46, 36, 30, 14), *_pins(30, 20, 10, 5, 3, 5), *_pins(36, 59, 8, 5, 3, 5)],
    "esp32": [R(30, 10, 40, 64), R(36, 24, 28, 26, _A), L(38, 14, 62, 14, 2, _W), L(62, 14, 62, 20, 2, _W), *[R(24, y, 6, 3, _A) for y in range(20, 70, 8)], *[R(70, y, 6, 3, _A) for y in range(20, 70, 8)], R(42, 68, 16, 10, _A)],
    "stm32": [R(24, 12, 52, 62), R(38, 30, 24, 24, _A), C(43, 35, 2), *[R(18, y, 6, 3) for y in range(18, 70, 7)], *[R(76, y, 6, 3) for y in range(18, 70, 7)], R(42, 12, 16, 8, _W)],
    "sbc": [R(14, 18, 72, 52, _A), R(30, 32, 22, 22), R(60, 24, 30, 14), R(60, 42, 30, 14), *_pins(22, 21, 12, 3, 2, 5), R(22, 60, 16, 10, _W)],
    "wireless": [R(18, 36, 46, 36), R(26, 44, 20, 18, _A), L(64, 46, 76, 46, 4), L(76, 46, 76, 12, 4), C(76, 12, 5, _A), L(58, 22, 66, 14, 3, _A), L(52, 16, 64, 6, 3, _A)],
    "lipo": [R(14, 22, 66, 46), R(14, 34, 66, 20, _A), L(80, 30, 92, 22, 4, _A), L(80, 58, 92, 66, 4), C(92, 22, 3, _A), C(92, 66, 3)],
    "liion": [*[R(x, 22, 18, 52) for x in (16, 41, 66)], *[R(x + 5, 15, 8, 7, _A) for x in (16, 41, 66)], *[R(x, 38, 18, 18, _A) for x in (16, 41, 66)]],
    "charger": [R(12, 24, 76, 48), R(20, 32, 36, 18, _A), C(70, 40, 6, _W), C(70, 58, 6, _W), R(20, 58, 8, 6, _A), R(32, 58, 8, 6, _A), L(30, 24, 30, 12, 4), L(62, 24, 62, 12, 4, _A)],
    "bms": [R(10, 30, 80, 32), *[R(x, 36, 10, 12, _A) for x in (18, 34, 50, 66)], *_pins(16, 62, 10, 7, 3, 10), R(18, 52, 56, 4, _W)],
    "vreg": [R(32, 30, 36, 34), R(38, 12, 24, 18, _A), C(50, 20, 4, _W), L(38, 64, 38, 80, 4), L(50, 64, 50, 80, 4), L(62, 64, 62, 80, 4)],
    "pdb": [R(20, 12, 60, 64), *[R(x, y, 12, 10, _A) for x in (24, 64) for y in (18, 36, 58)], C(50, 40, 10, _W), L(44, 76, 40, 82, 5, _A), L(56, 76, 60, 82, 5)],
    "dcdc": [R(14, 26, 72, 44), C(34, 48, 13, _A), C(34, 48, 5), C(66, 40, 9, _W), C(66, 40, 4), R(56, 56, 22, 8, _A), L(4, 40, 14, 40, 4), L(86, 40, 96, 40, 4, _A)],
    "resistor": [L(4, 42, 96, 42, 3), R(26, 30, 48, 24, _A), R(34, 30, 5, 24), R(46, 30, 5, 24, _W), R(58, 30, 5, 24)],
    "capacitor": [R(30, 8, 40, 54), R(58, 8, 8, 54, _A), C(50, 14, 4, _W), L(42, 62, 42, 80, 3), L(58, 62, 58, 80, 3)],
    "inductor": [L(4, 56, 96, 56, 3), *[C(x, 44, 12, _A) for x in (28, 43, 57, 72)], *[C(x, 44, 6, _W) for x in (28, 43, 57, 72)], R(18, 56, 64, 6)],
    "diode": [L(4, 42, 96, 42, 3), R(30, 28, 40, 28), R(58, 28, 8, 28, _A), L(36, 66, 62, 66, 2), L(62, 66, 56, 62, 2), L(62, 66, 56, 70, 2)],
    "transistor": [R(30, 10, 40, 22, _A), C(50, 20, 5, _W), R(28, 30, 44, 30), L(36, 60, 36, 80, 4), L(50, 60, 50, 80, 4), L(64, 60, 64, 80, 4)],
    "ic": [R(32, 12, 36, 62), *[R(22, y, 10, 4, _A) for y in range(18, 70, 10)], *[R(68, y, 10, 4, _A) for y in range(18, 70, 10)], C(50, 12, 5, _W), C(40, 22, 2, _W)],
    "relay": [R(20, 24, 60, 46), R(28, 32, 26, 22, _A), C(68, 36, 4, _W), C(68, 50, 4, _W), *_pins(28, 70, 5, 10, 4, 10), L(58, 24, 74, 8, 5)],
    "sensor": [R(20, 30, 60, 38, _A), C(37, 47, 12), C(63, 47, 12), C(37, 47, 6, _W), C(63, 47, 6, _W), *_pins(34, 68, 4, 9, 3, 12)],
    "connector": [R(16, 30, 30, 34, _A), R(54, 30, 30, 34), R(46, 38, 8, 5), R(46, 52, 8, 5), L(16, 40, 4, 40, 5), L(16, 54, 4, 54, 5), L(84, 40, 96, 40, 5, _A), L(84, 54, 96, 54, 5, _A)],
    "solder": [L(14, 72, 48, 42, 10, _A), L(48, 42, 68, 26, 6), L(68, 26, 84, 12, 3), C(14, 72, 6), C(88, 8, 3, _A), L(10, 80, 60, 80, 3)],
    "meter": [R(26, 6, 48, 74, _A), R(32, 12, 36, 22, _W), C(50, 52, 13), L(50, 52, 58, 44, 3, _W), C(38, 72, 4), C(62, 72, 4)],
    "proto": [R(10, 16, 80, 58), R(14, 20, 72, 50, _W), *[C(x, y, 2) for x in range(20, 84, 8) for y in (28, 36, 54, 62)], L(20, 45, 80, 45, 3, _A)],
}

# 5 x 7 capitals, digits and the few marks a spec needs; each row is five bits
_FONT = {
    "0": "0E11131519110E", "1": "040C040404040E", "2": "0E11010204081F", "3": "1F02040201110E", "4": "02060A121F0202", "5": "1F101E0101110E", "6": "0608101E11110E",
    "7": "1F010204080808", "8": "0E11110E11110E", "9": "0E11110F01020C", "A": "0E11111F111111", "B": "1E11111E11111E", "C": "0E11101010110E", "D": "1C12111111121C",
    "E": "1F10101E10101F", "F": "1F10101E101010", "G": "0E11101711110F", "H": "1111111F111111", "I": "0E04040404040E", "J": "0702020202120C", "K": "11121418141211",
    "L": "1010101010101F", "M": "111B1515111111", "N": "11111915131111", "O": "0E11111111110E", "P": "1E11111E101010", "Q": "0E11111115120D", "R": "1E11111E141211",
    "S": "0F10100E01011E", "T": "1F040404040404", "U": "1111111111110E", "V": "11111111110A04", "W": "1111111515150A", "X": "11110A040A1111", "Y": "1111110A040404",
    "Z": "1F01020408101F", ".": "000000000000C4", "-": "0000001F000000", "/": "00010204081000", " ": "00000000000000",
}
_FONT["."] = "00000000000C0C"


def _label_shapes(text: str) -> list:
    text = "".join(ch for ch in text.upper().replace("Ω", "R").replace("µ", "U") if ch in _FONT)[:14].strip()
    if not text:
        return []
    cell = 1.0 if len(text) <= 16 else 0.8  # one font pixel, in grid units
    x0 = 50 - (len(text) * 6 - 1) * cell / 2
    out = []
    for i, ch in enumerate(text):
        for row in range(7):
            bits = int(_FONT[ch][row * 2 : row * 2 + 2], 16)
            out += [R(x0 + (i * 6 + col) * cell, 88 + row * cell, cell, cell) for col in range(5) if bits & (16 >> col)]
    return out


def _png(rows: list[bytearray]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


def draw(family: str, colour: int, label: str, view: int) -> bytes:
    """View 0 is the front; view 1 is mirrored on a warmer background with the colours swapped."""
    background = bytes(BACKGROUNDS[view])
    rows = [bytearray(background * SIZE) for _ in range(SIZE)]
    accent = COLOURS[colour]
    palette = {_I: accent, _A: INK, _W: WHITE} if view else {_I: INK, _A: accent, _W: WHITE}

    def span(y: int, x0: int, x1: int, pixel: bytes) -> None:
        x0, x1 = max(x0, 0), min(x1, SIZE)
        if 0 <= y < SIZE and x1 > x0:
            rows[y][x0 * 3 : x1 * 3] = pixel * (x1 - x0)

    def disc(cx: int, cy: int, radius: int, pixel: bytes) -> None:
        for dy in range(-radius, radius + 1):
            half = int((radius * radius - dy * dy) ** 0.5)
            span(cy + dy, cx - half, cx + half, pixel)

    def mirrored(x: float, width: float = 0) -> float:
        return 100 - x - width if view else x

    for shape in DRAWINGS[family]:
        pixel = bytes(palette[shape[-1]])
        if shape[0] == "r":
            _, x, y, w, h, _c = shape
            x = mirrored(x, w)
            for py in range(int(y * SCALE), int((y + h) * SCALE)):
                span(py, int(x * SCALE), int((x + w) * SCALE), pixel)
        elif shape[0] == "c":
            _, cx, cy, radius, _c = shape
            disc(int(mirrored(cx) * SCALE), cy * SCALE, radius * SCALE, pixel)
        else:
            _, x1, y1, x2, y2, width, _c = shape
            x1, x2 = mirrored(x1) * SCALE, mirrored(x2) * SCALE
            y1, y2 = y1 * SCALE, y2 * SCALE
            steps = int(max(abs(x2 - x1), abs(y2 - y1)) // 2) + 1
            for i in range(steps + 1):
                disc(int(x1 + (x2 - x1) * i / steps), int(y1 + (y2 - y1) * i / steps), width * SCALE // 2, pixel)
    for _, x, y, w, h, _c in _label_shapes(label):  # never mirrored
        for py in range(int(y * SCALE), int((y + h) * SCALE)):
            span(py, int(x * SCALE), int((x + w) * SCALE), bytes(INK))
    return _png(rows)


# ───────────── what is stamped on each type ─────────────
LABELS = {
    "camdrone": ("camera", "flight_time_min:MIN"), "fpv": ("battery_cells", "camera"), "edu": ("camera", "flight_time_min:MIN"), "motor": ("stator", "kv:KV"),
    "prop": ("diameter_in:IN", "blades:B"), "esc": ("continuous_a:A", "cells"), "fc": ("mcu", "cells"), "gps": ("update_rate_hz:HZ", "accuracy_m:M"),
    "gimbal": ("axes:AXIS", "payload_g:G"), "arduino": ("mcu",), "esp32": ("mcu", "flash_mb:M"), "stm32": ("mcu",), "lipo": ("cells", "capacity_mah"),
    "liion": ("cells", "capacity_mah"), "agri": ("tank_capacity_l:L", "rotors:R"), "inspect": ("optical_zoom:X", "ingress_rating"), "kit": ("wheelbase_mm:MM", "battery_cells"),
    "frame": ("wheelbase_mm:MM",), "gear": ("height_mm:MM", "load_kg:KG"), "radio": ("channels:CH", "device"), "telemetry": ("frequency_mhz", "power_mw:MW"),
    "sbc": ("ram_gb:GB", "clock_mhz"), "wireless": ("band",), "charger": ("power_w:W", "cells"), "bms": ("cells", "max_current_a:A"), "vreg": ("output_v:V", "max_current_a:A"),
    "pdb": ("max_current_a:A", "cells"), "dcdc": ("output_v:V", "power_w:W"), "resistor": ("resistance_ohm:R", "power_w:W"), "capacitor": ("capacitance_uf:UF", "voltage_v:V"),
    "inductor": ("inductance_uh:UH", "current_a:A"), "diode": ("voltage_v:V", "current_a:A"), "transistor": ("voltage_v:V", "current_a:A"), "ic": ("package", "pack_qty:PC"),
    "relay": ("channels:CH", "current_a:A"), "sensor": ("family",), "connector": ("kind", "pairs:P"), "solder": ("power_w:W", "max_temp_c:C"), "meter": ("counts",),
    "proto": ("size",),
}


def label_for(family: str, specs: list[tuple]) -> str:
    values = {key: value for key, _label, value, _unit, _kind in specs}
    parts = []
    for item in LABELS[family]:
        key, _, suffix = item.partition(":")
        value = values.get(key, "").replace("-class", "").replace(" multi-constellation", "")
        parts.append(f"{value}{suffix}")
    text = " ".join(parts)
    return text if len(text) <= 14 else parts[0]


# ───────────── files ─────────────
def drawing_keys(family: str, colour: int, label: str) -> list[str]:
    slug = "".join(ch if ch.isascii() and ch.isalnum() else "-" for ch in label.lower().replace("Ω", "r").replace("ω", "r").replace("µ", "u"))
    return [f"{family}-{colour:02d}-{slug}-{view + 1}.png" for view in range(len(BACKGROUNDS))]


def has_photo(family) -> bool:
    return bool(family.photo) and (PHOTOS / family.photo).exists()


def photo_file(name: str) -> tuple:
    side = 1024 if name.endswith(".png") else 900  # the project photos' sizes
    return (lambda: (PHOTOS / name).read_bytes()), "image/png" if name.endswith(".png") else "image/webp", side, side


def drawing_file(family: str, colour: int, label: str, view: int) -> tuple:
    """(render, content type, width, height); the picture is only drawn when it is written."""
    return (lambda: draw(family, colour, label, view)), "image/png", SIZE, SIZE
