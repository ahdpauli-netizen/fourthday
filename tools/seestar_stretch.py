"""Stretch a Seestar photo (same filter as seestar_slide.py) keeping its full frame, for Reel sources.
python3 tools/seestar_stretch.py SRC OUT.jpg [--top Y] [--bottom Y] [--gamma G] [--sat S] [--denoise]
Keeps rows top..bottom (default 0..height-130, dropping the Seestar watermark bar)."""
import argparse, numpy as np
from PIL import Image, ImageEnhance, ImageFilter
ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--top", type=int, default=0); ap.add_argument("--bottom", type=int)
ap.add_argument("--gamma", type=float, default=1.0); ap.add_argument("--sat", type=float, default=1.15)
ap.add_argument("--denoise", action="store_true")
a = ap.parse_args()
im = Image.open(a.src).convert("RGB"); W, H = im.size
im = im.crop((0, a.top, W, a.bottom or H - 130))
if a.denoise: im = im.filter(ImageFilter.MedianFilter(3))
f = np.asarray(im).astype(np.float32) / 255; lum = f.mean(axis=2)
lo, hi = np.percentile(lum, 1.5), np.percentile(lum, 99.9)
f = np.clip((f - lo) / max(hi - lo, 1e-3), 0, 1) ** a.gamma
im = ImageEnhance.Color(Image.fromarray((f * 255).astype(np.uint8))).enhance(a.sat)
im.save(a.out, quality=94); print(a.out, im.size)
