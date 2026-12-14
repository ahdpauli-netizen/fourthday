"""Variations of Adriano's Seestar photos for carousels: 4:5 crop + a light filter.

python3 tools/seestar_slide.py SRC OUT.jpg --center X Y --width W [--gamma G] [--sat S] [--warm T] [--denoise]
SRC is the original 1080x1920 Seestar export (the bottom 130 px watermark bar is never used).
--width is the crop width in source pixels (height = width*1.25); 1080 = full width.
"""
import argparse
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--center", nargs=2, type=float, required=True)
ap.add_argument("--width", type=int, default=1080)
ap.add_argument("--gamma", type=float, default=1.0, help="<1 brightens faint nebulae")
ap.add_argument("--sat", type=float, default=1.15)
ap.add_argument("--warm", type=float, default=0.0, help="+ warmer, - cooler (0.05 = subtle)")
ap.add_argument("--contrast", type=float, default=1.05)
ap.add_argument("--denoise", action="store_true")
a = ap.parse_args()

im = Image.open(a.src).convert("RGB")
W, H = im.size
H -= 130                                   # Seestar watermark bar
w = min(a.width, W); h = int(round(w * 1.25))
if h > H:
    h = H; w = int(round(h / 1.25))
x = int(min(max(a.center[0] - w / 2, 0), W - w)); y = int(min(max(a.center[1] - h / 2, 0), H - h))
im = im.crop((x, y, x + w, y + h))
if a.denoise:
    im = im.filter(ImageFilter.MedianFilter(3))
f = np.asarray(im).astype(np.float32) / 255
lum = f.mean(axis=2)
lo, hi = np.percentile(lum, 1.5), np.percentile(lum, 99.9)
f = np.clip((f - lo) / max(hi - lo, 1e-3), 0, 1) ** a.gamma
f[..., 0] *= 1 + a.warm; f[..., 2] *= 1 - a.warm
im = Image.fromarray((np.clip(f, 0, 1) * 255).astype(np.uint8))
im = ImageEnhance.Color(im).enhance(a.sat)
im = ImageEnhance.Contrast(im).enhance(a.contrast)
im = im.resize((1080, 1350), Image.LANCZOS)
im.save(a.out, quality=93)
print(a.out, "crop", (x, y, w, h))
