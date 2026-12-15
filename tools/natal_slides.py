"""Christmas 2026 carousel: the Star of Bethlehem hypotheses, NASA images, 1080x1350 slides."""
import sys, pathlib
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

W, H = 1080, 1350
SRC = pathlib.Path('natal/src'); OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'natal/slides'); OUT.mkdir(parents=True, exist_ok=True)
FB = '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf'
FM = '/usr/share/fonts/opentype/inter/Inter-Medium.otf'
FI = '/usr/share/fonts/opentype/inter/InterDisplay-MediumItalic.otf'
GOLD = (243, 205, 120)

def crop(im, cx, cy, ch):
    """4:5 crop centred at (cx, cy) with height ch (source pixels), resized to 1080x1350."""
    cw = ch * 4 / 5
    x0 = max(0, min(im.width - cw, cx - cw / 2)); y0 = max(0, min(im.height - ch, cy - ch / 2))
    return im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.LANCZOS)

def font(f, s): return ImageFont.truetype(f, s)

def wrap(d, text, fnt, maxw):
    out = []
    for para in text.split('\n'):
        line = ''
        for w in para.split():
            t = (line + ' ' + w).strip()
            if d.textlength(t, font=fnt) <= maxw: line = t
            else: out.append(line); line = w
        out.append(line)
    return out

def shade(im, top=0, bottom=0):
    """Dark gradient at top and/or bottom so text reads."""
    g = Image.new('L', (1, H))
    for y in range(H):
        a = 0
        if top: a = max(a, int(215 * max(0, 1 - y / top)))
        if bottom: a = max(a, int(225 * max(0, 1 - (H - y) / bottom)))
        g.putpixel((0, y), a)
    black = Image.new('RGB', (W, H), (0, 0, 0))
    return Image.composite(black, im, g.resize((W, H)))

def block(im, y, items, anchor='top'):
    """items: list of (text, font, size, color, gap_after). Draws centred lines from y."""
    d = ImageDraw.Draw(im)
    lines = []
    for text, f, s, col, gap in items:
        fnt = font(f, s)
        for l in wrap(d, text, fnt, W - 140): lines.append((l, fnt, col, int(s * 1.25)))
        lines[-1] = lines[-1][:3] + (int(s * 1.25) + gap,)
    total = sum(l[3] for l in lines)
    if anchor == 'bottom': y = y - total
    for l, fnt, col, lh in lines:
        d.text(((W - d.textlength(l, font=fnt)) / 2, y), l, font=fnt, fill=col)
        y += lh
    return im

def tag(im, text):
    d = ImageDraw.Draw(im); fnt = font(FM, 26)
    d.text((W - 40 - d.textlength(text, font=fnt), H - 52), text, font=fnt, fill=(200, 200, 200))
    return im

def boost(im, b=1.0, c=1.0, s=1.0):
    return ImageEnhance.Color(ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(b)).enhance(c)).enhance(s)

op = lambda n: Image.open(SRC / n).convert('RGB')

# 1. Cover: Jupiter and Saturn over a steeple cross (NASA/Bill Ingalls, 22 Dec 2020)
im = boost(crop(op('NHQ202012220001.jpg'), 1555, 1300, 2900), 1.25, 1.1)
im = shade(im, top=0, bottom=620)
block(im, H - 110, [("Que estrela os magos seguiram?", FB, 64, (255, 255, 255), 14),
                    ("A ciência tem três suspeitos. Deslize →", FM, 36, GOLD, 10),
                    ("What star did the Magi follow?", FI, 30, (190, 190, 190), 0)], anchor='bottom')
tag(im, 'NASA/Bill Ingalls').save(OUT / '1.jpg', quality=92)

# 2. Hypothesis 1: Jupiter + Saturn (great conjunction, 21 Dec 2020)
im = boost(crop(op('NHQ202012210002.tif'), 1200, 820, 1100), 1.3, 1.15)
im = shade(im, top=430, bottom=300)
block(im, 70, [("1 · JÚPITER + SATURNO", FB, 50, GOLD, 12),
               ("7 a.C.: três encontros em Peixes", FM, 38, (255, 255, 255), 8),
               ("Jupiter + Saturn, 7 BC: three meetings in Pisces", FI, 28, (190, 190, 190), 0)])
block(im, H - 100, [("Assim eles se viram em 21/12/2020:", FM, 32, (230, 230, 230), 4),
                    ("a um décimo de grau", FM, 32, (230, 230, 230), 0)], anchor='bottom')
tag(im, 'NASA/Bill Ingalls').save(OUT / '2.jpg', quality=92)

# 3. Hypothesis 2: Jupiter, the king planet (Hubble, 2017)
jup = op('GSFC_20171208_Archive_e000103.png').resize((1000, 1000), Image.LANCZOS)
im = Image.new('RGB', (W, H), (0, 0, 0)); im.paste(jup, (40, 250))
im = shade(im, top=330, bottom=260)
block(im, 70, [("2 · JÚPITER, O PLANETA-REI", FB, 50, GOLD, 12),
               ("3–2 a.C.: encontros com Régulo e Vênus", FM, 38, (255, 255, 255), 8),
               ("Jupiter, the king planet: meetings with Regulus and Venus", FI, 28, (190, 190, 190), 0)])
block(im, H - 100, [("17/06/2 a.C.: Júpiter e Vênus quase se tocam,", FM, 32, (230, 230, 230), 4),
                    ("como uma só estrela no céu da Babilônia", FM, 32, (230, 230, 230), 0)], anchor='bottom')
tag(im, 'NASA, ESA, A. Simon (GSFC)').save(OUT / '3.jpg', quality=92)

# 4. Hypothesis 3: a comet (NEOWISE + ISS trail, NASA/Bill Ingalls 2020)
im = boost(crop(op('NHQ202007180001.tif'), 2750, 2050, 3300), 1.15, 1.1)
im = shade(im, top=560, bottom=120)
block(im, 70, [("3 · UM COMETA", FB, 50, GOLD, 12),
               ("5 a.C.: visível por mais de 70 dias", FM, 38, (255, 255, 255), 8),
               ("A comet, 5 BC: seen for over 70 days", FI, 28, (190, 190, 190), 22),
               ("Um cientista da NASA calculou que um cometa muito perto da Terra pode parecer parado sobre um lugar", FM, 32, (230, 230, 230), 0)])
tag(im, 'Cometa NEOWISE e a ISS · NASA/Bill Ingalls').save(OUT / '4.jpg', quality=92)

# 5. Verse card over the Dec 2020 sunset with Saturn and Jupiter (NASA/Bill Ingalls)
im = boost(crop(op('NHQ202012130001.tif'), 4200, 1827, 3655), 1.1, 1.05)
im = shade(im, top=820, bottom=0)
block(im, 150, [("“E eis que a estrela que viram no Oriente os precedia, até que, chegando, parou sobre onde estava o menino.”", FI, 46, (255, 255, 255), 20),
                ("Mateus 2:9", FB, 36, GOLD, 40),
                ("Feliz Natal · Merry Christmas", FM, 34, (220, 220, 220), 0)])
tag(im, 'Céu de dezembro de 2020 · NASA/Bill Ingalls').save(OUT / '5.jpg', quality=92)
print('ok')
