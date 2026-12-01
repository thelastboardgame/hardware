"""Host uploader & 425x425 (237 PPI) 1:1 Square 4-Color BWRY face converter for Prototype v3
(`GDEF0253F16` / `GDEF0253F17`, `JD79665` over 3-wire 9-bit SPI Edge-Socket Hub).
- Converts any 1:1 game face PNG to 425x425 4-color BWRY with neutral-grey text clamping and packs
  2bpp rows padded to 428 px (107 bytes/row x 425 rows = 45,475 bytes).
- Generates 4 crisp 425x425 (`237 PPI`) `PANEL_LOOK` demo faces matching `v2` (`200x200`) for
  1:1 visual comparison across `v1`, `v2`, `45mm compact`, and `v3`.
"""

from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parent.parent / "fonts"
DEMO_OUT = Path(__file__).resolve().parent.parent / "faces"

S = 425
SS = 2

PALETTE_DEVICE = np.array([
    (0, 0, 0),        # 00 = Black
    (255, 255, 255),  # 01 = White
    (255, 255, 0),    # 10 = Yellow
    (255, 0, 0),      # 11 = Red
], dtype=np.float32)

PANEL_LOOK_BWRY = np.array([
    (0x24, 0x24, 0x27),  # Black  -> soft charcoal
    (0xC6, 0xC3, 0xBA),  # White  -> warm matte e-paper grey
    (0xC4, 0x8A, 0x14),  # Yellow -> warm golden ochre
    (0x80, 0x22, 0x1C),  # Red    -> deep crimson / brick
], dtype=np.uint8)


def dither_bwry_sq(img_rgb: Image.Image) -> np.ndarray:
    small = img_rgb.convert("RGB").resize((S, S), Image.Resampling.LANCZOS)
    src = np.asarray(small, dtype=np.float32)
    arr = src.copy()
    idx_out = np.zeros((S, S), dtype=np.uint8)
    for y in range(S):
        for x in range(S):
            old = arr[y, x]
            orig = src[y, x]
            neutral = (max(orig) - min(orig)) < 18.0
            if neutral:
                k = 0 if np.mean(old) < 135.0 else 1
            else:
                dists = np.sum((PALETTE_DEVICE - old) ** 2, axis=1)
                k = int(np.argmin(dists))
            idx_out[y, x] = k
            err = old - PALETTE_DEVICE[k]
            if neutral:
                err = np.mean(err) * np.ones(3, dtype=np.float32) * 0.5
            if x + 1 < S:
                arr[y, x + 1] = np.clip(arr[y, x + 1] + err * (7.0 / 16.0), 0, 255)
            if y + 1 < S:
                if x > 0:
                    arr[y + 1, x - 1] = np.clip(arr[y + 1, x - 1] + err * (3.0 / 16.0), 0, 255)
                arr[y + 1, x] = np.clip(arr[y + 1, x] + err * (5.0 / 16.0), 0, 255)
                if x + 1 < S:
                    arr[y + 1, x + 1] = np.clip(arr[y + 1, x + 1] + err * (1.0 / 16.0), 0, 255)
    return idx_out


def pack_jd79665(idx: np.ndarray) -> bytes:
    """Pad 425 px rows to 428 px (107 bytes/row x 425 rows = 45,475 bytes)."""
    padded = np.ones((S, 428), dtype=np.uint8)
    padded[:, :S] = idx
    reshaped = padded.reshape(-1, 4)
    packed = ((reshaped[:, 0] << 6) | (reshaped[:, 1] << 4) | (reshaped[:, 2] << 2) | reshaped[:, 3]).astype(np.uint8)
    return packed.tobytes()


def fnt(weight: str, px: int):
    for cand in [FONTS / f"Rubik-{weight}.ttf", Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf")]:
        if cand.exists():
            return ImageFont.truetype(str(cand), px * SS)
    try:
        return ImageFont.load_default(size=px * SS)
    except TypeError:
        return ImageFont.load_default()


def make_demo_sq_tile(title: str, rank: str, kind: str, accent_rgb: tuple[int, int, int]) -> Image.Image:
    cs = S * SS
    sc = S / 200.0
    img = Image.new("RGB", (cs, cs), (255, 255, 255))
    d = ImageDraw.Draw(img)
    pad = int(9 * sc * SS)
    d.rounded_rectangle([pad, pad, cs - pad, cs - pad], radius=int(10 * sc * SS), outline=(0, 0, 0), width=int(3 * sc * SS))

    d.rounded_rectangle([pad + int(6 * sc * SS), pad + int(6 * sc * SS), cs - pad - int(6 * sc * SS), pad + int(36 * sc * SS)],
                        radius=int(6 * sc * SS), fill=accent_rgb)
    fg = (0, 0, 0) if accent_rgb == (255, 255, 0) else (255, 255, 255)
    d.text((pad + int(13 * sc * SS), pad + int(9 * sc * SS)), rank, fill=fg, font=fnt("Bold", int(19 * sc)))
    d.text((cs - pad - int(13 * sc * SS), pad + int(13 * sc * SS)), title, fill=fg, font=fnt("Bold", int(12 * sc)), anchor="ra")

    cx, cy = cs // 2, int(cs * 0.58)
    r = int(46 * sc * SS)
    lw = int(3 * sc * SS)
    if kind == "sun":
        for i in range(12):
            ang = i * (np.pi / 6.0)
            a1, a2 = ang - 0.12, ang + 0.12
            ray = [(cx + int((r + 14 * sc * SS) * np.cos(ang)), cy + int((r + 14 * sc * SS) * np.sin(ang))),
                   (cx + int((r - 6 * sc * SS) * np.cos(a1)), cy + int((r - 6 * sc * SS) * np.sin(a1))),
                   (cx + int((r - 6 * sc * SS) * np.cos(a2)), cy + int((r - 6 * sc * SS) * np.sin(a2)))]
            d.polygon(ray, fill=(0, 0, 0))
        d.ellipse([cx - r + int(8 * sc * SS), cy - r + int(8 * sc * SS), cx + r - int(8 * sc * SS), cy + r - int(8 * sc * SS)],
                  fill=(255, 255, 0), outline=(0, 0, 0), width=lw)
        d.ellipse([cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2],
                  fill=(255, 0, 0), outline=(0, 0, 0), width=lw)
    elif kind == "crown":
        pts = [(cx - r, cy + r // 2), (cx - r, cy - r // 2), (cx - r // 2, cy + int(4 * sc * SS)),
               (cx, cy - int(r * 0.78)), (cx + r // 2, cy + int(4 * sc * SS)), (cx + r, cy - r // 2), (cx + r, cy + r // 2)]
        d.polygon(pts, fill=(255, 255, 0))
        d.line(pts + [pts[0]], fill=(0, 0, 0), width=lw)
        d.rectangle([cx - r, cy + r // 2 - int(8 * sc * SS), cx + r, cy + r // 2 + int(6 * sc * SS)],
                    fill=(255, 0, 0), outline=(0, 0, 0), width=lw)
    elif kind == "shield":
        pts = [(cx - r * 0.85, cy - r * 0.72), (cx + r * 0.85, cy - r * 0.72),
               (cx + r * 0.85, cy + r * 0.08), (cx, cy + r * 0.90), (cx - r * 0.85, cy + r * 0.08)]
        d.polygon(pts, fill=(255, 0, 0))
        d.line(pts + [pts[0]], fill=(0, 0, 0), width=lw)
        d.ellipse([cx - int(16 * sc * SS), cy - int(18 * sc * SS), cx + int(16 * sc * SS), cy + int(14 * sc * SS)],
                  fill=(255, 255, 0), outline=(0, 0, 0), width=lw)
    else:
        for yy in range(cy - int(r * 0.8), cy + int(r * 0.8)):
            t = (yy - (cy - int(r * 0.8))) / max(1, int(1.6 * r))
            d.line([(cx - int(r * 0.85), yy), (cx + int(r * 0.85), yy)], fill=(255, int(255 * (1 - t)), 0))
        d.rectangle([cx - int(r * 0.85), cy - int(r * 0.8), cx + int(r * 0.85), cy + int(r * 0.8)],
                    outline=(0, 0, 0), width=lw)
        d.polygon([(cx, cy - int(r * 0.55)), (cx + int(r * 0.55), cy + int(r * 0.55)),
                   (cx - int(r * 0.55), cy + int(r * 0.55))], fill=(0, 0, 0))
    return img


def generate_demo_sq_faces():
    DEMO_OUT.mkdir(parents=True, exist_ok=True)
    specs = [
        ("sq_01_sun",    "SOLAR",   "I",   "sun",    (0, 0, 0)),
        ("sq_02_crown",  "REGENT",  "IV",  "crown",  (255, 0, 0)),
        ("sq_03_shield", "BASTION", "VII", "shield", (255, 255, 0)),
        ("sq_04_ember",  "FORGE",   "IX",  "ember",  (0, 0, 0)),
    ]
    for name, title, rank, kind, acc in specs:
        src = make_demo_sq_tile(title, rank, kind, acc)
        idx = dither_bwry_sq(src)
        panel_rgb = PANEL_LOOK_BWRY[idx]
        Image.fromarray(panel_rgb, mode="RGB").resize((S * 2, S * 2), Image.Resampling.NEAREST).save(DEMO_OUT / f"{name}.png")
        (DEMO_OUT / f"{name}.bin").write_bytes(pack_jd79665(idx))
    print(f"Generated {len(specs)} 425x425 (237 PPI) 1:1 square BWRY faces in {DEMO_OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen-demo-faces", action="store_true")
    ap.add_argument("--port", type=str, default=None)
    ap.add_argument("images", nargs="*")
    args = ap.parse_args()
    if args.gen_demo_faces:
        generate_demo_sq_faces()
    elif args.port and args.images:
        import serial
        with serial.Serial(args.port, 921600, timeout=30) as ser:
            ser.write(b"I")
            ser.readline()
            for slot, img_path in enumerate(args.images[:16]):
                payload = pack_jd79665(dither_bwry_sq(Image.open(img_path)))
                ser.write(b"F" + bytes([slot]) + payload)
                ser.readline()
            ser.write(b"R")
            print(ser.readline().decode(errors="ignore").strip())
