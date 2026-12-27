#!/usr/bin/env python3
"""Fourth Day: automatic astrophotography posts for Instagram @fourthday_.

Commands:
  prepare [--count N]     Fill queue/ with up to N new images (cropped JPEG + meta.json).
  publish [--dry-run]     Publish the oldest queued item that has a caption.txt.
  refresh-token           Refresh the long-lived Instagram token (valid for 60 days).
  check-token             Show which account the token belongs to (no posting).

Secrets come only from environment variables, never from files in this repo:
  IG_ACCESS_TOKEN   Instagram long-lived token (required for publish/refresh/check)
  NASA_API_KEY      NASA api.nasa.gov key (optional, used only as an APOD fallback)
"""

import argparse
import datetime as dt
import html
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "queue"
POSTED = ROOT / "posted"
HISTORY = ROOT / "history.json"

IG_USER_ID = os.environ.get("IG_USER_ID", "17841479712033797")
IG_API = "https://graph.instagram.com/" + os.environ.get("IG_API_VERSION", "v23.0")
REPO = os.environ.get("GITHUB_REPOSITORY", "ahdpauli-netizen/fourthday")
BRANCH = os.environ.get("PUBLISH_BRANCH", "main")

TARGET_W, TARGET_H = 1080, 1350  # 4:5 portrait
MIN_SHORT_SIDE = 1000
MIN_DESCRIPTION = 250  # characters of source text needed to write a caption with a curiosity
MAX_CROP_LOSS = 0.5  # skip images where the 4:5 crop would keep less than half the width/height
MAX_DOWNLOAD = 80 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 400_000_000

UA = {"User-Agent": "fourthday-bot/1.0 (+https://github.com/%s)" % REPO}
session = requests.Session()
session.headers.update(UA)


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def get(url, **kw):
    kw.setdefault("timeout", 60)
    r = session.get(url, **kw)
    r.raise_for_status()
    return r


def strip_html(s):
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s or "", flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>|</p>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", s)).strip()


# ---------------------------------------------------------------- sources
# Each source yields candidate dicts:
#   key, source, title, description, credit, image_url, page_url, distance (optional)


def is_public_domain(credit, copyright_):
    """APOD: keep agency images; skip anything marked copyright/license or credited only to a person."""
    text = strip_html(credit) + " " + strip_html(copyright_)
    if re.search(r"copyright|licen[sc]e|\u00a9|\(c\)", text, re.I):
        return False
    return bool(re.search(r"\b(NASA|ESA|ESO|NOIRLab|JPL|STScI|NSF|CSA|JAXA|SDO|Hubble|Webb|Chandra|"
                          r"Juno|Cassini|Gemini|CTIO|KPNO|Rubin)\b", text))


def src_apod():
    """NASA APOD via the new science.nasa.gov endpoint. Skips copyrighted images."""
    url = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"
    pages = list(range(1, 40))
    random.shuffle(pages)
    for page in pages[:10]:
        try:
            items = get(url, params={"per_page": 50, "page": page}).json()
        except Exception as e:  # noqa: BLE001
            log("  apod page %d: %s" % (page, e))
            continue
        if isinstance(items, dict):
            items = items.get("items") or items.get("data") or []
        n_img = n_pd = 0
        if items:
            log("  apod sample credit=%r copyright=%r" % (strip_html(items[0].get("credit"))[:80],
                                                          strip_html(items[0].get("copyright"))[:80]))
        for it in items:
            if it.get("media_type") != "image":
                continue
            n_img += 1
            if not is_public_domain(it.get("credit") or "", it.get("copyright") or ""):
                continue
            n_pd += 1
            img = it.get("hdurl") or it.get("url") or ""
            if "apod-basic" in img or "/image-article/" in img:
                continue
            desc = re.sub(r"^\s*Explanation:\s*", "", strip_html(it.get("explanation")))
            yield {
                "key": "apod:%s" % it.get("date"),
                "source": "NASA APOD",
                "title": strip_html(it.get("title")),
                "description": desc,
                "credit": re.sub(r"^\s*(Image|Video)?\s*Credits?\s*:\s*", "",
                                 strip_html(it.get("credit"))) or "NASA",
                "image_url": img,
                "page_url": it.get("permalink") or it.get("url"),
                "date": it.get("date"),
            }
        log("  apod page %d: %d items, %d images, %d public domain" % (page, len(items), n_img, n_pd))


NASA_QUERIES = [
    "nebula", "galaxy", "star cluster", "supernova remnant", "spiral galaxy",
    "Hubble nebula", "Webb galaxy", "Chandra", "planetary nebula", "star forming region",
    "Jupiter Juno", "Saturn Cassini", "Mars surface", "Moon", "aurora from space",
]
NASA_BAD = re.compile(
    r"\b(astronaut|engineer|technician|test|launch|rollout|crew|ceremony|history|model|"
    r"hardware|assembly|poster|logo|annotated|labell?ed|comparison|infographic|spectrum|spectra|"
    r"briefing|meeting|clean ?room|mockup|artist|illustration|concept|rendering|"
    r"animation|graphic|chart|diagram)\b", re.I)


def src_nasa_images():
    """NASA Image and Video Library (public domain, NASA credit)."""
    queries = NASA_QUERIES[:]
    random.shuffle(queries)
    items = []
    for q in queries[:4]:
        try:
            data = get("https://images-api.nasa.gov/search",
                       params={"q": q, "media_type": "image", "page": random.randint(1, 3)}).json()
        except Exception as e:  # noqa: BLE001
            log("  nasa search %r: %s" % (q, e))
            continue
        found = data.get("collection", {}).get("items", [])
        log("  nasa search %r: %d results" % (q, len(found)))
        items += found
    random.shuffle(items)
    for it in items:
        d = (it.get("data") or [{}])[0]
        text = "%s %s %s" % (d.get("title", ""), d.get("description", ""), " ".join(d.get("keywords") or []))
        if NASA_BAD.search(text) or not ASTRO_CATEGORY.search(text):
            continue
        nasa_id = d.get("nasa_id")
        if not nasa_id:
            continue
        yield {
            "key": "nasa:%s" % nasa_id,
            "source": "NASA Image Library",
            "title": d.get("title", "").strip(),
            "description": strip_html(d.get("description", "")),
            "credit": (d.get("secondary_creator") or d.get("photographer") or "NASA").strip(),
            "image_url": lambda nid=nasa_id: nasa_asset(nid),
            "page_url": "https://images.nasa.gov/details/%s" % nasa_id,
            "date": (d.get("date_created") or "")[:10],
        }


def nasa_asset(nasa_id):
    files = [x["href"] for x in get("https://images-api.nasa.gov/asset/%s" % nasa_id).json()
             ["collection"]["items"]]
    for suffix in ("~large.jpg", "~orig.jpg", "~medium.jpg"):
        for f in files:
            if f.lower().endswith(suffix):
                return f.replace("http://", "https://")
    return None


# djangoplicity sites (ESA/Webb, ESA/Hubble, ESO, NOIRLab) share one layout.
DJANGO_SITES = {
    "esawebb": {"name": "ESA/Webb", "base": "https://esawebb.org/images/",
                "large": "https://cdn.esawebb.org/archives/images/large/{id}.jpg",
                "credit": "ESA/Webb, NASA & CSA"},
    "esahubble": {"name": "ESA/Hubble", "base": "https://esahubble.org/images/",
                  "large": "https://cdn.esahubble.org/archives/images/large/{id}.jpg",
                  "credit": "ESA/Hubble & NASA"},
    "eso": {"name": "ESO", "base": "https://www.eso.org/public/images/",
            "large": "https://cdn.eso.org/images/large/{id}.jpg",
            "credit": "ESO"},
    "noirlab": {"name": "NOIRLab", "base": "https://noirlab.edu/public/images/",
                "large": "https://noirlab.edu/public/media/archives/images/large/{id}.jpg",
                "credit": "NOIRLab/NSF/AURA"},
}
DJANGO_SKIP = re.compile(r"(^|[^a-z])(art|ann|anim|fig|chart|graph|logo|org|ext|outreach|pho|eso-)", re.I)


def django_ids(site):
    """Image ids from a random page of the site's image archive (and its feed)."""
    base = site["base"]
    ids = []
    cats = ["galaxies", "nebulae", "starclusters", "stars", "solarsystem"]
    random.shuffle(cats)
    cat = base + "archive/category/%s/" % cats[0]
    urls = [cat + "page/%d/" % random.randint(2, 6), cat, base + "archive/category/%s/" % cats[1], base]
    for url in urls:
        try:
            text = get(url).text
        except Exception as e:  # noqa: BLE001
            log("  %s: %s" % (url, e))
            continue
        path = re.escape(re.sub(r"^https://[^/]+", "", base))
        ids += re.findall(r'(?:href=["\']|["\']url["\']\s*:\s*["\']|id["\']?\s*:\s*["\'])%s([a-z0-9-]+)/' % path, text)
        ids += re.findall(r'\bid\s*:\s*["\']([a-z0-9-]+)["\']', text)
        if ids:
            break
    seen, out = set(), []
    for i in ids:
        if i not in seen and i not in ("page", "archive", "potw", "potm", "iotw", "feed", "search", "viewall", "list"):
            seen.add(i)
            out.append(i)
    return out


def django_meta(site, image_id):
    page_url = site["base"] + image_id + "/"
    t = get(page_url).text

    def meta(prop):
        m = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]+content=["\']([^"\']*)' % prop, t, re.I) \
            or re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']%s["\']' % prop, t, re.I)
        return html.unescape(m.group(1)).strip() if m else ""

    title = meta("og:title") or strip_html((re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S) or [None, ""])[1])
    title = re.sub(r"\s*\|\s*(ESA/Webb|ESA/Hubble|ESO|NOIRLab).*$", "", title)
    # Full description: paragraphs of the main column before the "About the Image" box.
    # The text right after the page title, up to the "About the Image" box.
    body = strip_html(t.split("About the Image")[0])
    idx = body.rfind(title) if title else -1
    desc = body[idx + len(title):].strip() if idx >= 0 else ""
    alt = ""
    m = re.search(r"\[Image Description:(.*?)\]", desc, re.S | re.I)
    if m:
        alt = m.group(1).strip()
        desc = desc[:m.start()].strip()
    desc = re.split(r"\n\s*(?:Credit:|Usage of |Are you a journalist)", desc)[0].strip()
    if len(desc) < 80 or len(desc) > 8000:
        desc = meta("og:description") or meta("description")

    def field(label):
        m = re.search(r">\s*%s:?\s*</(?:td|th|div|span|strong|b)>\s*<(?:td|div|span)[^>]*>(.*?)</(?:td|div|span)>"
                      % label, t, re.S | re.I)
        return strip_html(m.group(1)) if m else ""

    credit = field("Credit") or ""
    if not credit:
        m = re.search(r"Credit:\s*</[^>]+>\s*(.*?)</(?:div|p)>", t, re.S | re.I)
        credit = strip_html(m.group(1)) if m else site["credit"]
    return {
        "title": title,
        "description": desc,
        "credit": credit,
        "alt_text": alt,
        "distance": field("Distance"),
        "name": field("Name"),
        "constellation": field("Constellation"),
        "type": field("Type"),
        "category": ", ".join(strip_html(c) for c in re.findall(
            r'href=["\'][^"\']*/images/archive/category/[^"\']*["\'][^>]*>(.*?)</a>',
            t.split("About the Object", 1)[-1] if "About the Object" in t else "", re.S)),
        "page_url": page_url,
    }


def make_django_source(slug):
    site = DJANGO_SITES[slug]

    def src():
        ids = django_ids(site)
        random.shuffle(ids)
        for image_id in ids:
            if DJANGO_SKIP.search(image_id):
                continue
            key = "%s:%s" % (slug, image_id)

            def lazy(image_id=image_id):
                return site["large"].format(id=image_id)

            yield {"key": key, "source": site["name"], "image_url": lazy,
                   "lazy_meta": lambda image_id=image_id: django_meta(site, image_id)}

    src.__name__ = "src_" + slug
    return src


SOURCES = [src_apod, src_nasa_images] + [make_django_source(s) for s in DJANGO_SITES]


# ---------------------------------------------------------------- image work


def download_image(url):
    r = session.get(url, timeout=120, stream=True)
    r.raise_for_status()
    buf = io.BytesIO()
    for chunk in r.iter_content(1 << 16):
        buf.write(chunk)
        if buf.tell() > MAX_DOWNLOAD:
            raise ValueError("image too large to download")
    buf.seek(0)
    im = Image.open(buf)
    im = ImageOps.exif_transpose(im)
    return im.convert("RGB")


def smart_crop(im, tw=TARGET_W, th=TARGET_H):
    """Crop to tw:th around the brightest area (where astronomical objects usually are)."""
    w, h = im.size
    target = tw / th
    if w / h > target:  # too wide: choose x
        cw, ch = int(round(h * target)), h
    else:  # too tall: choose y
        cw, ch = w, int(round(w / target))
    small = im.convert("L").resize((max(1, w // 16), max(1, h // 16))).filter(ImageFilter.GaussianBlur(4))
    sw, sh = small.size
    px = small.load()
    tot = sx = sy = 0.0
    for y in range(sh):
        for x in range(sw):
            v = px[x, y] ** 2
            tot += v
            sx += v * x
            sy += v * y
    cx = (sx / tot + 0.5) * w / sw if tot else w / 2
    cy = (sy / tot + 0.5) * h / sh if tot else h / 2
    # Blend toward the centre so the crop does not hug an edge.
    cx = 0.6 * cx + 0.4 * w / 2
    cy = 0.6 * cy + 0.4 * h / 2
    left = int(min(max(cx - cw / 2, 0), w - cw))
    top = int(min(max(cy - ch / 2, 0), h - ch))
    return im.crop((left, top, left + cw, top + ch)).resize((tw, th), Image.LANCZOS)


MIN_COLOURFULNESS = 8  # below this the image reads as black and white


def colourfulness(im):
    """Average chroma (max-min channel) over the non-dark pixels. ~0 for black and white.

    Dark sky is ignored so a colourful nebula on a black background still counts as colour."""
    px = [p for p in im.convert("RGB").resize((256, 256)).getdata() if max(p) > 40]
    if not px:
        return 0.0
    return sum(max(p) - min(p) for p in px) / len(px)


def save_jpeg(im, path):
    for q in (92, 88, 82, 75):
        im.save(path, "JPEG", quality=q, optimize=True, progressive=True)
        if path.stat().st_size < 7.5 * 1024 * 1024:
            return
    raise ValueError("could not get JPEG under 8 MB")


# ---------------------------------------------------------------- history / queue


def load_history():
    if HISTORY.exists():
        return json.loads(HISTORY.read_text())
    return {"posted": {}}


def save_history(h):
    HISTORY.write_text(json.dumps(h, indent=2, ensure_ascii=False, sort_keys=True) + "\n")


def known_keys():
    h = load_history()
    keys = set(h["posted"]) | set(h.get("rejected", {}))
    for d in QUEUE.glob("*/meta.json"):
        keys.add(json.loads(d.read_text())["key"])
    return keys


def queue_items():
    return sorted(p for p in QUEUE.glob("*") if (p / "meta.json").exists())


ASTRO_CATEGORY = re.compile(
    r"nebula|galax|star|cluster|solar system|planet|comet|sky|moon|sun|quasar|black hole|"
    r"cosmolog|milky way|aurora|eclipse|supernova|asteroid", re.I)
BAD_TYPE = re.compile(r"artwork|illustration|chart|animation|\bgraphic|logo|collage", re.I)


def materialize(cand):
    """Fill in metadata, download and check the image. Returns the image, or raises ValueError."""
    if "lazy_meta" in cand:
        cand.update(cand.pop("lazy_meta")())
    if not cand.get("title") or len(cand.get("description") or "") < MIN_DESCRIPTION:
        raise ValueError("description too short for a good caption")
    if NASA_BAD.search(cand["title"]) or BAD_TYPE.search(cand.get("type") or ""):
        raise ValueError("not an astronomical photo (%s / %s)" % (cand["title"], cand.get("type")))
    if "category" in cand and not ASTRO_CATEGORY.search(cand["category"] or ""):
        raise ValueError("category not astronomical (%r)" % cand["category"])
    url = cand["image_url"]() if callable(cand["image_url"]) else cand["image_url"]
    if not url:
        raise ValueError("no image file")
    cand["image_url"] = url
    im = download_image(url)
    w, h = im.size
    ratio = (w / h) / (TARGET_W / TARGET_H)
    if min(ratio, 1 / ratio) < MAX_CROP_LOSS:
        raise ValueError("shape too far from 4:5 (%dx%d)" % (w, h))
    if min(w, h * TARGET_W / TARGET_H) < MIN_SHORT_SIDE:
        raise ValueError("too small (%dx%d)" % (w, h))
    c = colourfulness(im)
    cand["colourfulness"] = round(c, 1)
    if c < MIN_COLOURFULNESS:
        raise ValueError("black and white (colourfulness %.1f)" % c)
    return im


def prepare_one(known, sources, tries_per_source=25):
    for src in sources:
        log("source: %s" % src.__name__)
        try:
            tries = 0
            for cand in src():
                if cand["key"] in known:
                    continue
                tries += 1
                if tries > tries_per_source:
                    break
                try:
                    im = materialize(cand)
                except Exception as e:  # noqa: BLE001
                    log("  skip %s: %s" % (cand["key"], e))
                    known.add(cand["key"])
                    continue
                w, h = im.size
                slug = re.sub(r"[^a-z0-9]+", "-", cand["key"].lower()).strip("-")[:60]
                stamp = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).strftime("%Y%m%d%H%M%S")
                d = QUEUE / ("%s-%s" % (stamp, slug))
                d.mkdir(parents=True)
                save_jpeg(smart_crop(im), d / "image.jpg")
                cand["original_size"] = [w, h]
                cand["prepared_at"] = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds") + "Z"
                (d / "meta.json").write_text(json.dumps(cand, indent=2, ensure_ascii=False) + "\n")
                known.add(cand["key"])
                log("  queued %s -> %s" % (cand["key"], d.relative_to(ROOT)))
                return d
        except Exception as e:  # noqa: BLE001
            log("  source failed: %s" % e)
    return None


def nasa_video(nasa_id):
    files = [x["href"] for x in get("https://images-api.nasa.gov/asset/%s" % nasa_id).json()["collection"]["items"]]
    for suffix in ("~large.mp4", "~orig.mp4", "~medium.mp4"):
        for f in files:
            if f.lower().endswith(suffix):
                return f.replace("http://", "https://").replace(" ", "%20")
    sys.exit("No mp4 found for %s" % nasa_id)


def make_video(url, dest, start=0.0, duration=59.0):
    """Download a video and make an Instagram-ready 4:5 MP4 (H.264/AAC, 1080x1350, <= 60 s)."""
    src = dest.with_suffix(".src.mp4")
    with session.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(src, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(start), "-i", str(src), "-t", str(min(duration, 59)),
                    "-vf", "crop='min(iw,ih*4/5)':'min(ih,iw*5/4)',scale=1080:1350,fps=30,format=yuv420p",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "23", "-maxrate", "8M", "-bufsize", "16M",
                    "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-movflags", "+faststart", str(dest)], check=True)
    src.unlink()
    log("  video %s: %.1f MB" % (dest.name, dest.stat().st_size / 1e6))


def cmd_add_nasa(args):
    """Queue a hand-picked post from NASA Image Library ids (several ids = carousel, in that order)."""
    d = QUEUE / args.folder
    d.mkdir(parents=True, exist_ok=False)
    metas = []
    for n, nasa_id in enumerate(args.ids, 1):
        d0 = get("https://images-api.nasa.gov/search", params={"nasa_id": nasa_id}).json()["collection"]["items"][0]["data"][0]
        info = {"nasa_id": nasa_id, "title": d0.get("title"), "description": strip_html(d0.get("description", "")),
                "credit": (d0.get("secondary_creator") or d0.get("photographer") or "NASA").strip()}
        if d0.get("media_type") == "video":
            if n == 1:
                sys.exit("The first slide must be a photo.")
            info["video_url"] = nasa_video(nasa_id)
            make_video(info["video_url"], d / ("image-%d.mp4" % n), args.start, args.duration)
            log("  slide %d: video %s" % (n, nasa_id))
        else:
            info["image_url"] = nasa_asset(nasa_id)
            im = download_image(info["image_url"])
            save_jpeg(smart_crop(im), d / ("image.jpg" if n == 1 else "image-%d.jpg" % n))
            info["original_size"] = list(im.size)
            log("  slide %d: %s %s" % (n, nasa_id, im.size))
        metas.append(info)
    meta = {"key": "nasa:" + args.ids[0], "source": "NASA Image Library", "title": metas[0]["title"],
            "description": metas[0]["description"], "credit": metas[0]["credit"], "slides": metas,
            "prepared_at": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds") + "Z"}
    (d / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")


def cmd_add_url(args):
    """Queue a hand-picked image from a direct URL (e.g. a new NASA release not in the Image Library).
    Several space-separated URLs make a carousel; if the folder already exists, they are appended as
    extra slides (image-2.jpg, image-3.jpg ...) and the existing image.jpg/caption are kept."""
    d = QUEUE / args.folder
    urls = args.url.split()
    if d.exists():
        n = 1 + len([p for p in d.glob("image-[0-9]*")])
        meta = json.loads((d / "meta.json").read_text())
        for u in urls:
            n += 1
            im = download_image(u)
            save_jpeg(smart_crop(im), d / ("image-%d.jpg" % n))
            meta.setdefault("slides", []).append({"image_url": u, "original_size": list(im.size)})
            log("  slide %d: %s %s" % (n, u, im.size))
        (d / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
        return
    d.mkdir(parents=True)
    im = download_image(urls[0])
    save_jpeg(smart_crop(im), d / "image.jpg")
    meta = {"key": args.key, "source": args.source, "image_url": urls[0], "title": args.title,
            "credit": args.credit, "page_url": args.page, "original_size": list(im.size),
            "colourfulness": round(colourfulness(im), 1),
            "prepared_at": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds") + "Z"}
    (d / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    log("  %s %s" % (args.key, im.size))
    if len(urls) > 1:
        args.url = " ".join(urls[1:])
        cmd_add_url(args)


def cmd_selftest(args):
    """Find one usable image per source and report, without touching the queue."""
    ok = 0
    known = known_keys()
    for src in SOURCES:
        log("== %s" % src.__name__)
        found = None
        try:
            for i, cand in enumerate(src()):
                if i >= 25:
                    break
                if cand["key"] in known:
                    continue
                try:
                    im = materialize(cand)
                except Exception as e:  # noqa: BLE001
                    log("  skip %s: %s" % (cand["key"], e))
                    continue
                found = (cand, im)
                break
        except Exception as e:  # noqa: BLE001
            log("  source failed: %r" % e)
        if found:
            cand, im = found
            ok += 1
            log("OK   %s | %s | %dx%d | colour=%s | dist=%r | type=%r | cat=%r | credit=%r | desc=%d chars" % (
                cand["key"], cand.get("title"), im.size[0], im.size[1], cand.get("colourfulness"), cand.get("distance"),
                cand.get("type"), cand.get("category"), cand.get("credit"), len(cand.get("description") or "")))
            log("     desc: %s..." % (cand.get("description") or "")[:160].replace("\n", " "))
        else:
            log("FAIL %s: nothing usable" % src.__name__)
    log("%d/%d sources working" % (ok, len(SOURCES)))


def cmd_carousel(args):
    """Add a black-and-white copy as the 2nd slide, to reveal the structure behind the colours."""
    d = ROOT / args.folder
    im = Image.open(d / "image.jpg").convert("L")
    im = ImageOps.autocontrast(im, cutoff=0.5).convert("RGB")
    save_jpeg(im, d / "image-2.jpg")
    log("added %s" % (d / "image-2.jpg").relative_to(ROOT))


MINE = ROOT / "mine"


def queue_own_photo(known):
    """Move the next of Adriano's own Seestar photos (mine/<nn>-<slug>/) into the queue."""
    for d in sorted(p for p in MINE.glob("*") if (p / "meta.json").exists()):
        meta = json.loads((d / "meta.json").read_text())
        if meta["key"] in known:
            continue
        stamp = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).strftime("%Y%m%d%H%M%S")
        dest = QUEUE / ("%s-%s" % (stamp, d.name.split("-", 1)[1]))
        shutil.move(str(d), str(dest))
        known.add(meta["key"])
        log("  queued own photo %s -> %s" % (meta["key"], dest.relative_to(ROOT)))
        return dest
    return None


def cmd_prepare(args):
    QUEUE.mkdir(exist_ok=True)
    known = known_keys()
    have = len(queue_items())
    made = []
    # One of Adriano's own photos per daily run, while there are any left.
    if not args.source and have < args.count:
        d = queue_own_photo(known)
        if d:
            made.append(d)
    # Rotate sources so the feed mixes observatories; start after the last one used.
    order = [s for s in SOURCES if not args.source or args.source in s.__name__]
    random.shuffle(order)
    while have + len(made) < args.count:
        d = prepare_one(known, order)
        if not d:
            log("no new image found this round")
            break
        made.append(d)
        order = order[1:] + order[:1]
    print(json.dumps([str(d.relative_to(ROOT)) for d in made]))


# ---------------------------------------------------------------- Instagram


def ig(method, path, **params):
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token:
        sys.exit("IG_ACCESS_TOKEN is not set")
    params["access_token"] = token
    url = "%s/%s" % (IG_API, path)
    r = session.request(method, url, params=params if method == "GET" else None,
                        data=params if method != "GET" else None, timeout=60)
    try:
        body = r.json()
    except ValueError:
        body = {"raw": r.text[:500]}
    if r.status_code >= 400 or "error" in body:
        sys.exit("Instagram API error %s: %s" % (r.status_code, json.dumps(body.get("error", body))))
    return body


def raw_url(path):
    return "https://raw.githubusercontent.com/%s/%s/%s" % (REPO, BRANCH, path.relative_to(ROOT).as_posix())


def wait_container(container, tries=30):
    for _ in range(tries):
        st = ig("GET", container, fields="status_code,status").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            sys.exit("Media container failed: %s" % st)
        time.sleep(5)
    sys.exit("Media container not ready after 150 s")


# Weekly plan (Adriano, 2026-12-14): Mon/Wed/Fri video (Reel), Tue carousel (~6 images), Thu single image.
# Adriano, 2026-12-14 evening: a Reel every weekday at 12h, a carousel Mon/Wed/Fri at 18h (Brasília).
def slot_format(now):
    return "video" if now.hour < 16 else "carousel"


def item_format(d):
    if (d / "video.mp4").exists():
        return "video"
    if any(d.glob("image-[0-9]*")):
        return "carousel"
    return "static"


def cmd_publish(args):
    items = [d for d in queue_items() if (d / "caption.txt").exists()]
    if args.folder:
        # A one-off post outside the queue (e.g. especial/<folder>), Adriano's explicit request.
        items = [ROOT / args.folder]
        args.format = "any"
    if not items:
        sys.exit("No queued item has a caption.txt yet; nothing to publish.")
    d = items[0]
    if args.format != "any":
        want = args.format
        if want == "auto":
            brt = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3)))
            want = slot_format(brt)
        match = [i for i in items if item_format(i) == want]
        if want == "carousel":
            # Adriano, 2026-12-14: his own photos also rotate as single filtered images in the 18h slot.
            match = [i for i in items if item_format(i) == "carousel" or (item_format(i) == "static"
                     and json.loads((i / "meta.json").read_text()).get("own_photo"))]
        if match:
            d = match[0]
        else:
            # Never skip a slot: fall back to a single image; at 12h then to anything but a carousel.
            fb = [i for i in items if item_format(i) == "static"]
            if not fb and want == "video":
                fb = [i for i in items if item_format(i) != "carousel"]
            if not fb:
                sys.exit("No captioned %s (or single image) in the queue; nothing to publish." % want)
            d = fb[0]
            print("::warning::No captioned %s in the queue; posting %s (%s) instead." % (want, d.name, item_format(d)))
    meta = json.loads((d / "meta.json").read_text())
    caption = (d / "caption.txt").read_text().strip()
    if len(caption) > 2200:
        sys.exit("Caption is %d characters; Instagram allows 2200." % len(caption))
    # Instagram allows only 5 hashtags per post since Dec 2025 (more get stripped or block
    # the post). Keep the first 5 and drop the rest.
    tags = re.findall(r"#\w+", caption)
    if len(tags) > 5:
        print("::warning::Caption has %d hashtags; keeping the first 5." % len(tags))
        for t in tags[5:]:
            caption = re.sub(r"[ \t]*%s\b" % re.escape(t), "", caption, count=1)
        caption = caption.strip()
    if (d / "video.mp4").exists():
        files = [d / "video.mp4"]
    else:
        # image.jpg first, then image-2.jpg / image-2.mp4, image-3 ... (up to 10) for a carousel
        files = [d / "image.jpg"] + sorted((p for p in d.glob("image-[0-9]*") if p.suffix in (".jpg", ".mp4")),
                                           key=lambda p: int(p.stem.split("-")[1]))
    urls = [raw_url(f) for f in files[:args.max_items]]
    if len(files) > args.max_items:
        print("::warning::%d files; only the first %d are posted." % (len(files), args.max_items))
    log("item:    %s (%s)\nfiles:   %s\nchars:   %d" % (d.name, item_format(d), "\n         ".join(urls), len(caption)))
    if args.dry_run:
        print("DRY RUN, nothing published.\n\n" + caption)
        return
    for url in urls:
        head = session.head(url, timeout=30)
        if head.status_code != 200:
            sys.exit("File URL is not public yet (%s): %s" % (head.status_code, url))
    if urls[0].endswith("/video.mp4"):
        reel = dict(media_type="REELS", video_url=urls[0], caption=caption, share_to_feed="true")
        # Trial Reel (TRIAL_REELS=1): shown to non-followers first; Instagram moves it to the
        # profile and followers by itself if it performs well (SS_PERFORMANCE).
        container = None
        if os.environ.get("TRIAL_REELS") == "1":
            try:
                container = ig("POST", "%s/media" % IG_USER_ID, trial_params=json.dumps(
                    {"graduation_strategy": "SS_PERFORMANCE"}), **reel)["id"]
                print("Trial Reel (non-followers first).")
            except SystemExit as e:
                print("::warning::Trial Reel refused (%s); posting a normal Reel." % e)
        if container is None:
            container = ig("POST", "%s/media" % IG_USER_ID, **reel)["id"]
        wait_container(container, tries=120)
    elif len(urls) == 1:
        container = ig("POST", "%s/media" % IG_USER_ID, image_url=urls[0], caption=caption)["id"]
    else:
        children = []
        for u in urls:
            if u.endswith(".mp4"):
                children.append(ig("POST", "%s/media" % IG_USER_ID, media_type="VIDEO", video_url=u,
                                   is_carousel_item="true")["id"])
            else:
                children.append(ig("POST", "%s/media" % IG_USER_ID, image_url=u, is_carousel_item="true")["id"])
        for c in children:
            wait_container(c, tries=120)  # videos take a few minutes to process
        container = ig("POST", "%s/media" % IG_USER_ID, media_type="CAROUSEL",
                       children=",".join(children), caption=caption)["id"]
    wait_container(container)
    if args.check_only:
        print("::notice::CHECK ONLY: Instagram accepted the container with %d item(s); nothing published." % len(urls))
        return
    media_id = ig("POST", "%s/media_publish" % IG_USER_ID, creation_id=container)["id"]
    link = ig("GET", media_id, fields="permalink").get("permalink")
    POSTED.mkdir(exist_ok=True)
    dest = POSTED / d.name
    shutil.move(str(d), str(dest))
    h = load_history()
    h["posted"][meta["key"]] = {
        "media_id": media_id, "permalink": link, "title": meta.get("title"),
        "folder": str(dest.relative_to(ROOT)),
        "posted_at": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds") + "Z",
    }
    save_history(h)
    print("Published: %s" % link)


def cmd_refresh(args):
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token:
        sys.exit("IG_ACCESS_TOKEN is not set")
    r = session.get("https://graph.instagram.com/refresh_access_token",
                    params={"grant_type": "ig_refresh_token", "access_token": token}, timeout=60)
    body = r.json()
    if "access_token" not in body:
        sys.exit("Refresh failed: %s" % json.dumps(body.get("error", body)))
    days = int(body.get("expires_in", 0)) // 86400
    log("Token refreshed; valid for %d more days." % days)
    out = os.environ.get("GITHUB_OUTPUT")
    if out and body["access_token"] != token:
        print("::add-mask::" + body["access_token"])
        with open(out, "a") as f:
            f.write("new_token=%s\nchanged=true\n" % body["access_token"])


def cmd_recent(args):
    """Print the account's latest media as GitHub annotations (readable without the full log)."""
    for path, fields in (("me", "user_id,username,account_type"), (IG_USER_ID, "username,followers_count")):
        try:
            print("::notice::%s -> %s" % (path, json.dumps(ig("GET", path, fields=fields))))
        except SystemExit as e:
            print("::warning::%s -> %s" % (path, e))
    for m in ig("GET", "%s/media" % IG_USER_ID, fields="timestamp,permalink,caption", limit=4).get("data", []):
        print("::notice::%s %s %s" % (m.get("timestamp"), m.get("permalink"), (m.get("caption") or "")[:60].replace("\n", " ")))


def cmd_check(args):
    me = ig("GET", "me", fields="user_id,username,account_type")
    print(json.dumps(me))


# ---------------------------------------------------------------- Insights

INSIGHTS = ROOT / "insights"


def ig_try(path, **params):
    try:
        return ig("GET", path, **params)
    except SystemExit as e:
        log("insights: %s -> %s" % (path, e))
        return None


def total_value(body, name):
    for m in (body or {}).get("data", []):
        if m.get("name") == name:
            if "total_value" in m:
                return m["total_value"].get("value"), m["total_value"].get("breakdowns")
            vals = m.get("values") or []
            return (vals[-1].get("value") if vals else None), None
    return None, None


def cmd_insights(args):
    """Collect reach of recent posts and of the account; flag weak distribution."""
    INSIGHTS.mkdir(exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    today = now.date().isoformat()
    me = ig("GET", IG_USER_ID, fields="username,followers_count,follows_count,media_count")
    followers = int(me.get("followers_count") or 0)

    # Account metrics lag: the last 24 h often read as 0, so use the 24 h before that.
    since = int((now - dt.timedelta(days=2)).timestamp())
    until = int((now - dt.timedelta(days=1)).timestamp())
    account = {"followers": followers, "media_count": me.get("media_count")}
    for metric in ("reach", "views", "accounts_engaged", "total_interactions"):
        body = ig_try("%s/insights" % IG_USER_ID, metric=metric, period="day",
                      metric_type="total_value", since=since, until=until)
        account[metric], _ = total_value(body, metric)
    body = ig_try("%s/insights" % IG_USER_ID, metric="reach", period="day", metric_type="total_value",
                  breakdown="follow_type", since=since, until=until)
    _, bd = total_value(body, "reach")
    for b in bd or []:
        for r in b.get("results", []):
            key = (r.get("dimension_values") or ["?"])[0].lower()
            account["reach_" + key] = r.get("value")

    posts = []
    h = load_history()
    for key, p in sorted(h["posted"].items(), key=lambda kv: kv[1]["posted_at"], reverse=True)[:30]:
        if "media_id" not in p:  # posted by hand, no media id recorded
            continue
        body = ig_try(p["media_id"] + "/insights", metric="reach,views,likes,comments,saved,shares")
        vals = {m["name"]: (m.get("values") or [{}])[0].get("value") for m in (body or {}).get("data", [])}
        posted = dt.datetime.fromisoformat(p["posted_at"].rstrip("Z")).replace(tzinfo=dt.timezone.utc)
        posts.append(dict(key=key, title=p.get("title"), permalink=p.get("permalink"),
                          posted_at=p["posted_at"], hours=round((now - posted).total_seconds() / 3600), **vals))

    # Daily account snapshots, one per date.
    daily_path = INSIGHTS / "daily.json"
    daily = json.loads(daily_path.read_text()) if daily_path.exists() else {}
    daily[today] = account
    daily_path.write_text(json.dumps(daily, indent=2, sort_keys=True) + "\n")

    # Alerts. A post "only reached followers" when reach <= followers + 2 after 24 h.
    alerts = []
    mature = [p for p in posts if p["hours"] >= 24 and p.get("reach") is not None]
    if len(mature) >= 3 and all(p["reach"] <= followers + 2 for p in mature[:3]):
        alerts.append("Os 3 últimos posts (com mais de 24 h) alcançaram %s contas, praticamente só os %d "
                      "seguidores: o Instagram não está mostrando para quem não segue."
                      % ("/".join(str(p["reach"]) for p in mature[:3]), followers))
    days = sorted(daily)
    week = [daily[d].get("reach") or 0 for d in days[-7:]]
    prev = [daily[d].get("reach") or 0 for d in days[-14:-7]]
    if len(days) >= 14 and sum(prev) >= 50 and sum(week) < 0.5 * sum(prev):
        alerts.append("O alcance da conta nos últimos 7 dias (%d) caiu mais da metade em relação aos 7 "
                      "dias anteriores (%d)." % (sum(week), sum(prev)))

    state_path = INSIGHTS / "latest.json"
    old = json.loads(state_path.read_text()) if state_path.exists() else {}
    last = old.get("last_notified")
    notify = bool(alerts) and (not last or (now.date() - dt.date.fromisoformat(last)).days >= 3)
    state = dict(updated_at=now.replace(tzinfo=None).isoformat(timespec="seconds") + "Z",
                 account=account, posts=posts, alerts=alerts, notify=notify,
                 last_notified=today if notify else last)
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")

    lines = ["# Insights @%s (%s)" % (me.get("username"), today), "",
             "Seguidores: %d · alcance (24 h até ontem): %s · não seguidores: %s · visualizações: %s"
             % (followers, account.get("reach"), account.get("reach_non_follower"), account.get("views")), "",
             "| Post | Horas | Alcance | Visualiz. | Curtidas | Coment. | Salvos | Compart. |",
             "|---|---|---|---|---|---|---|---|"]
    for p in posts:
        lines.append("| [%s](%s) | %s | %s | %s | %s | %s | %s | %s |" % (
            (p["title"] or p["key"])[:50], p["permalink"], p["hours"], p.get("reach"), p.get("views"),
            p.get("likes"), p.get("comments"), p.get("saved"), p.get("shares")))
    lines += ["", "Alertas: " + ("; ".join(alerts) if alerts else "nenhum")]
    (INSIGHTS / "report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("prepare")
    pp.add_argument("--count", type=int, default=3)
    pp.add_argument("--source", help="only this source, e.g. apod, nasa, esawebb, esahubble, eso, noirlab")
    pb = sub.add_parser("publish")
    pb.add_argument("--dry-run", action="store_true")
    pb.add_argument("--folder", help="publish this folder (path from the repo root) instead of the queue")
    pb.add_argument("--max-items", type=int, default=10, help="carousel items to post (Instagram allows up to 20)")
    pb.add_argument("--check-only", action="store_true", help="build the Instagram container but do not publish")
    pb.add_argument("--format", default="any", help="auto (by weekday), video, carousel, static or any (oldest)")
    pc = sub.add_parser("carousel")
    pc.add_argument("folder", help="queue/<folder> to add a black-and-white 2nd slide to")
    sub.add_parser("selftest")
    sub.add_parser("refresh-token")
    sub.add_parser("check-token")
    sub.add_parser("insights")
    sub.add_parser("recent")
    pa = sub.add_parser("add-nasa")
    pa.add_argument("folder", help="queue folder name; its timestamp prefix sets the posting order")
    pa.add_argument("ids", nargs="+", help="NASA Image Library ids, one per slide (videos allowed after the 1st)")
    pa.add_argument("--start", type=float, default=0.0, help="video: start second")
    pa.add_argument("--duration", type=float, default=59.0, help="video: length in seconds (max 59)")
    pu = sub.add_parser("add-url")
    for a in ("folder", "key", "url", "title", "credit", "source", "page"):
        pu.add_argument(a)
    args = p.parse_args()
    {"prepare": cmd_prepare, "selftest": cmd_selftest, "carousel": cmd_carousel, "publish": cmd_publish,
     "refresh-token": cmd_refresh, "check-token": cmd_check, "insights": cmd_insights, "add-nasa": cmd_add_nasa, "add-url": cmd_add_url, "recent": cmd_recent}[args.cmd](args)


if __name__ == "__main__":
    main()
