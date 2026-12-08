"""Pillow WE purple rounded-square icon generator with zero-dependency PNG fallback."""

from __future__ import annotations

import io
import struct
import zlib
from pathlib import Path


def _minimal_purple_png() -> bytes:
    """Construct a valid 1x1 WE-purple RGBA PNG without Pillow."""
    raw_scanline = b"\x00\x6c\x2b\xd9\xff"  # filter=0, RGBA=(108, 43, 217, 255)

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    idat = zlib.compress(raw_scanline)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def _render_pillow_image(size: int = 256):
    from PIL import Image, ImageDraw

    s = max(16, int(size))
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = max(1, round(s * 0.04))
    radius = max(4, round(s * 0.23))
    draw.rounded_rectangle(
        (pad, pad, s - pad, s - pad),
        radius=radius,
        fill=(108, 43, 217, 255),
    )

    inner_pad = max(2, round(s * 0.11))
    inner_radius = max(3, round(s * 0.18))
    draw.rounded_rectangle(
        (inner_pad, inner_pad, s - inner_pad, s - inner_pad),
        radius=inner_radius,
        fill=(139, 61, 232, 255),
    )

    cx = s // 2
    cy = round(s * 0.70)
    stroke = max(2, round(s * 0.065))
    for factor in (0.38, 0.26, 0.14):
        r = max(2, round(s * factor))
        draw.arc(
            (cx - r, cy - r, cx + r, cy + r),
            start=220,
            end=320,
            fill=(255, 255, 255, 255),
            width=stroke,
        )

    dot_r = max(2, round(s * 0.052))
    draw.ellipse((cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r), fill=(255, 255, 255, 255))
    return img


def generate_png_bytes(size: int = 256) -> bytes:
    """Return PNG icon bytes (WE purple rounded-square), falling back to a minimal 1x1 PNG if Pillow is absent."""
    try:
        img = _render_pillow_image(size=size)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return _minimal_purple_png()


def generate_ico_bytes() -> bytes:
    """Return multi-resolution ICO bytes, falling back to PNG bytes when Pillow is unavailable."""
    try:
        img = _render_pillow_image(size=256)
        buf = io.BytesIO()
        img.save(
            buf,
            format="ICO",
            sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
        return buf.getvalue()
    except Exception:
        return generate_png_bytes(size=64)


def write_icons(dir_path: str | Path) -> tuple[Path, Path]:
    """Write `icon.ico` and `icon.png` into `dir_path` and return `(ico_path, png_path)`."""
    out_dir = Path(dir_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    ico_path = out_dir / "icon.ico"
    png_path = out_dir / "icon.png"
    ico_path.write_bytes(generate_ico_bytes())
    png_path.write_bytes(generate_png_bytes(size=256))
    return ico_path, png_path
