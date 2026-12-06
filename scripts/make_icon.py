"""Generate assets/lampflow.ico (multi-size 32-bit RGBA ICO) with zero dependencies."""

from pathlib import Path
import struct
import zlib


def _make_png(size: int) -> bytes:
    w = h = size
    cx = (w - 1) / 2.0
    cy = (h - 1) / 2.0
    r_outer = size * 0.45
    r_inner = size * 0.21

    raw = bytearray()
    for y in range(h):
        raw.append(0)  # PNG filter type 0
        for x in range(w):
            dx, dy = x - cx, y - cy
            dist = (dx * dx + dy * dy) ** 0.5
            if r_inner <= dist <= r_outer:
                t = x / max(1, w - 1)
                r = int(0 + 165 * t)
                g = int(215 - 150 * t)
                b = 255
                a = 255
            elif dist < r_inner:
                r, g, b, a = 15, 17, 23, 255
            else:
                r, g, b, a = 0, 0, 0, 0
            raw.extend((r, g, b, a))

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), 9)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def build_ico(out_path: Path) -> None:
    sizes = [16, 32, 48, 256]
    pngs = [_make_png(s) for s in sizes]
    out_path.parent.mkdir(parents=True, exist_ok=True)

    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = bytearray()
    for s, data in zip(sizes, pngs):
        w_byte = 0 if s == 256 else s
        entries.extend(struct.pack("<BBBBHHII", w_byte, w_byte, 0, 0, 1, 32, len(data), offset))
        offset += len(data)

    out_path.write_bytes(header + bytes(entries) + b"".join(pngs))


if __name__ == "__main__":
    target = Path(__file__).resolve().parent.parent / "assets" / "lampflow.ico"
    build_ico(target)
    print(f"Generated {target} ({target.stat().st_size} bytes)")
