"""Reel no estilo do @nasawebb a partir de fotos reais (Seestar ou NASA/ESA).

Uso:  python3 estilo_webb.py roteiro.json saida.mp4 [--size 1080x1920] [--stills pasta] [--mute]
(Por padrão o vídeo sai com uma trilha ambiente original, gerada pelo ffmpeg.)

O roteiro é uma lista de cenas (JSON). Cada cena:
  img       caminho da foto
  dur       segundos (padrão 4.5)
  text      frase principal (bold, centralizada)
  credit    crédito pequeno abaixo da frase
  focus     [x, y] 0-1 na foto: ponto fixo do zoom
  zoom      [inicio, fim] (padrão [1.0, 1.10])
  rot       graus de rotação ao longo da cena (padrão 0)
  crop      [topo, base] pixels a cortar da foto (ex.: faixa do Seestar)
  denoise   true para fotos do Seestar
  callout   {"at": [x, y], "mag": 4, "r": 0.17, "start": 0.5, "rings": false,
             "realce": false (contraste local no detalhe), "gamma": 1.0 (>1 escurece)}
            lupa: marcador no ponto, linha sobe e abre um balão com o detalhe ampliado
  card      true = cena de fundo preto só com texto (fecho), "sub" = linha menor, "cta" = convite em laranja embaixo (ex.: siga para mais vídeos)
Entre as cenas: transição de borrão vertical (a imagem nova escorre de cima).
"""
import sys, json, os, subprocess, argparse, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FPS, T = 30, 0.45                       # quadros/s, duração da transição
FB = '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf'
FR = '/usr/share/fonts/opentype/inter/Inter-Medium.otf'
ORANGE, YELLOW = np.array([60, 140, 255.]), np.array([90, 215, 255.])  # BGR

ap = argparse.ArgumentParser()
ap.add_argument('roteiro'); ap.add_argument('out')
ap.add_argument('--size', default='1080x1920'); ap.add_argument('--stills')
ap.add_argument('--preview', action='store_true', help='só salva um quadro por cena (rápido)')
ap.add_argument('--mute', action='store_true', help='sem trilha (padrão: trilha ambiente gerada aqui, original)')
a = ap.parse_args()
W, H = map(int, a.size.split('x'))
base_dir = os.path.dirname(os.path.abspath(a.roteiro))
scenes = json.load(open(a.roteiro))

ease = lambda u: u * u * (3 - 2 * u)
def back(u):  # easeOutBack: passa de 100% e volta ("pop")
    c = 1.9; u = u - 1; return 1 + (c + 1) * u ** 3 + c * u ** 2
clip = lambda v: float(np.clip(v, 0, 1))

def grade(img, denoise, glow_k=.25, light=False):
    """Cara Webb: preto fundo, contraste em S, cor mais viva, brilho suave nas luzes.
    light=True para imagens já tratadas pela NASA/ESA: só um toque de contraste."""
    if light:
        f = img.astype(np.float32) / 255
        return np.clip(0.85 * f + 0.15 * (f * f * (3 - 2 * f)), 0, 1)
    if denoise:
        img = cv2.fastNlMeansDenoisingColored(img, None, 4, 8, 7, 21)
    f = img.astype(np.float32) / 255
    lum = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    bp = np.percentile(lum, 8) * 0.85
    f = np.clip((f - bp) / (1 - bp), 0, 1)
    f = 0.7 * f + 0.3 * (f * f * (3 - 2 * f))
    f = f * 1.35 / (1 + 0.35 * f)  # comprime as luzes para o núcleo não estourar
    hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV); hsv[..., 1] = np.clip(hsv[..., 1] * 1.2, 0, 1)
    f = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    glow = cv2.GaussianBlur(np.clip(f - 0.7, 0, 1), (0, 0), max(f.shape[:2]) / 60)
    return np.clip(f + glow_k * glow, 0, 1)

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
band = lambda c: (1 - .45 * np.exp(-((yy / H - c) / .11) ** 2))[..., None]
VIG = (1 - 0.45 * np.clip(((xx / W - .5) ** 2 + (yy / H - .5) ** 2 * .6) * 2.2, 0, 1) ** 1.5)[..., None]

def text_layer(s, size, font, wrap, color=(255, 255, 255)):
    fnt = ImageFont.truetype(font, size)
    words, lines, cur = s.split(), [], ''
    for w_ in words:
        t = (cur + ' ' + w_).strip()
        if fnt.getlength(t) > wrap and cur: lines.append(cur); cur = w_
        else: cur = t
    lines.append(cur)
    lh = int(size * 1.28); h = lh * len(lines) + 40
    im = Image.new('RGBA', (W, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text(((W - fnt.getlength(l)) / 2, 20 + i * lh), l, font=fnt, fill=color + (255,))
    sh = im.split()[3].filter(ImageFilter.GaussianBlur(size / 6))
    arr = np.array(im).astype(np.float32) / 255
    return arr[..., 2::-1], arr[..., 3:], np.array(sh, np.float32)[..., None] / 255 * .75

def paste(frame, layer, y, alpha):
    rgb, al, sh = layer; h = rgb.shape[0]; y = int(y - h / 2)
    y0, y1 = max(y, 0), min(y + h, H)
    if y1 <= y0 or alpha <= 0: return
    r = slice(y0 - y, y1 - y); roi = frame[y0:y1]
    roi[:] = roi * (1 - sh[r] * alpha) 
    roi[:] = roi * (1 - al[r] * alpha) + rgb[r] * al[r] * alpha

class Scene:
    def __init__(s, c):
        s.c = c; s.dur = c.get('dur', 4.5)
        if c.get('card'):
            s.src = None
        else:
            img = cv2.imread(os.path.join(base_dir, c['img']))
            t, b = c.get('crop', [0, 0]); H0 = img.shape[0]; img = img[t:H0 - b]
            s.src = grade(img, c.get('denoise', False), c.get('glow', .25), c.get('grade') == 'leve')
            # versão com contraste local para o balão-lupa (mostra estrutura no detalhe ampliado)
            lab = cv2.cvtColor((s.src * 255).astype(np.uint8), cv2.COLOR_BGR2LAB)
            lab[..., 0] = cv2.createCLAHE(2.0, (8, 8)).apply(lab[..., 0])
            s.det = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR).astype(np.float32) / 255
            h, w = s.src.shape[:2]
            # coordenadas do roteiro são da foto original (antes do corte)
            s.xy = lambda q: np.array([q[0] * w, q[1] * H0 - t])
            s.base = max(W / w, H / h) * (1.06 if c.get('rot') else 1.0)
            s.f = s.xy(c.get('focus', [.5, .5]))
            # onde o foco cai no quadro sem zoom (foto centralizada), limitado para cobrir a tela
            s.fc = np.array([W / 2, H / 2]) + (s.f - [w / 2, h / 2]) * s.base
        s.ty = .22 if c.get('texto') == 'topo' else .68  # "texto": "topo" quando o objeto fica embaixo
        s.vig = VIG * band(s.ty + .02)
        big = int(W * .062)
        s.txt = text_layer(c['text'], big if not c.get('card') else int(W * .07), FB, W * .84) if c.get('text') else None
        s.sub = text_layer(c['sub'], int(W * .038), FR, W * .8, (230, 230, 230)) if c.get('sub') else None
        s.cta = text_layer(c['cta'], int(W * .046), FB, W * .8, (255, 170, 60)) if c.get('cta') else None
        s.cred = text_layer(c['credit'], int(W * .024), FR, W * .86, (200, 200, 200)) if c.get('credit') else None

    def M(s, z, ang):
        A = cv2.getRotationMatrix2D((0, 0), ang, z * s.base)
        A[:, 2] = s.fc - A[:, :2] @ s.f
        return A

    def frame(s, t):
        c = s.c; u = t / s.dur
        if s.src is None:
            fr = np.zeros((H, W, 3), np.float32) + 0.02
        else:
            z0, z1 = c.get('zoom', [1.0, 1.10]); z = z0 + (z1 - z0) * ease(u)
            ang = c.get('rot', 0) * (u - .5)
            A = s.M(z, ang)
            fr = cv2.warpAffine(s.src, A, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT) * s.vig
            if 'callout' in c: s.callout(fr, t, z, ang, A)
        # texto: entra depois da transição, sai antes da próxima
        al = clip((t - T) / .4) * clip((s.dur - T - t) / .35)
        if c.get('card'): al = clip((t - T) / .6)
        ty = H * (.47 if c.get('card') else s.ty)
        if s.txt: paste(fr, s.txt, ty, al)
        if s.sub: paste(fr, s.sub, ty + s.txt[0].shape[0] * .5 + H * .05, clip((t - T - .5) / .5))
        if s.cta: paste(fr, s.cta, H * .70, clip((t - T - 1.2) / .5))
        if s.cred: paste(fr, s.cred, ty + (s.txt[0].shape[0] * .5 if s.txt else 0) + H * .03, al * .8)
        return fr

    def callout(s, fr, t, z, ang, A):
        co = s.c['callout']; t0 = co.get('start', .5); r = int(co.get('r', .17) * W)
        p = s.xy(co['at'])
        m = A[:, :2] @ p + A[:, 2]
        top = r + H * (.07 if s.ty > .5 else s.ty + .09)  # não cobre o texto quando ele está no topo
        bc = np.array([m[0], max(m[1] - H * .2, top)])
        bc[0] = np.clip(bc[0], r + 30, W - r - 30)
        ov = np.zeros_like(fr); al = np.zeros((H, W, 1), np.float32); S = 4  # subpixel
        P = lambda q: (int(q[0] * 16), int(q[1] * 16))
        def ring(cen, rad, col, th, a_):
            o = np.zeros_like(fr); cv2.circle(o, P(cen), int(rad * 16), col, th, cv2.LINE_AA, S)
            msk = o.max(axis=2, keepdims=True) > 0
            return o, msk.astype(np.float32) * a_
        def put(o, a_):
            fr[:] = fr * (1 - a_) + o * a_
        mk = clip((t - t0 + .3) / .3)
        if mk > 0:  # marcador
            o, a_ = ring(m, W * .035 * (0.6 + .4 * back(mk)), (1, 1, 1), 3, mk); put(o, a_)
        ln = clip((t - t0) / .35)
        if ln > 0:  # linha sobe
            y_top = m[1] - W * .035 - (m[1] - W * .035 - (bc[1] + r)) * ease(ln)
            o = np.zeros_like(fr)
            cv2.line(o, P((m[0], m[1] - W * .035)), P((bc[0] + (m[0] - bc[0]) * (1 - ease(ln)), y_top)), (1, 1, 1), 3, cv2.LINE_AA, S)
            put(o, (o.max(axis=2, keepdims=True) > 0).astype(np.float32))
        pb = clip((t - t0 - .3) / .55)
        if pb > 0:  # balão com o detalhe ampliado
            sc = max(back(pb), .01); rr = max(int(r * sc), 2)
            mag = co.get('mag', 4)
            B = cv2.getRotationMatrix2D((0, 0), ang, z * s.base * mag)
            B[:, 2] = bc - B[:, :2] @ p
            patch = cv2.warpAffine(s.det if co.get('realce') else s.src, B, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
            patch = np.clip(patch, 0, 1) ** co.get('gamma', 1.0)  # >1 escurece um detalhe muito claro
            msk = np.zeros((H, W), np.float32); cv2.circle(msk, P(bc), rr * 16, 1, -1, cv2.LINE_AA, S)
            msk = msk[..., None]
            fr[:] = fr * (1 - msk) + patch * msk
            o, a_ = ring(bc, rr, (1, 1, 1), 4, 1.0); put(o, a_)
            ta = t - t0 - .3
            if 0 < ta < 2.2:  # arco laranja girando em volta
                o = np.zeros_like(fr); st = ta * 260
                cv2.ellipse(o, P(bc), (int((rr + W * .018) * 16),) * 2, 0, st - 120, st - 40, tuple(ORANGE / 255), 3, cv2.LINE_AA, S)
                put(o, (o.max(axis=2, keepdims=True) > 0).astype(np.float32) * clip((2.2 - ta) / .6))
            if co.get('rings') and ta > .4:  # anéis de pontos em ondas
                for k in range(5):
                    ak = clip((ta - .4 - k * .22) / .4)
                    if ak <= 0: continue
                    rad = r + W * (.07 + .085 * k); n = int(2 * np.pi * rad / (W * (.03 + .006 * k)))
                    col = (ORANGE + (YELLOW - ORANGE) * k / 4) / 255
                    pulse = .65 + .35 * np.sin(ta * 4 - k)
                    o = np.zeros_like(fr)
                    for j in range(n):
                        th_ = 2 * np.pi * j / n + ta * .15 * (-1) ** k
                        q = bc + rad * np.array([np.cos(th_), np.sin(th_)])
                        cv2.circle(o, P(q), int((2.5 + 1.8 * k) * 16 * W / 1080), tuple(col), -1, cv2.LINE_AA, S)
                    put(o, (o.max(axis=2, keepdims=True) > 0).astype(np.float32) * ak * pulse)

def vblur(img, k):
    k = int(k) | 1
    return cv2.blur(img, (1, k)) if k > 1 else img

def wipe(A, B, u):
    """Imagem nova escorre de cima com borrão vertical; a antiga é empurrada para baixo."""
    p = ease(u); y = int(p * H); k = 1 + H * .18 * np.sin(np.pi * u)
    A2, B2 = vblur(A, k), vblur(B, k * 1.3)
    out = np.empty_like(A)
    out[:y] = B2[H - y:]; out[y:] = A2[:H - y]
    return out

S = [Scene(c) for c in scenes]
starts = np.cumsum([0] + [s.dur - T for s in S[:-1]])
total = starts[-1] + S[-1].dur
def pad_args(d):
    """Trilha ambiente original (acordes graves que respiram + ruído marrom + eco), gerada
    pelo ffmpeg: Reels mudos rendem menos, e a API não deixa usar música do Instagram."""
    def ch(fs, ph):
        return '+'.join('%.3f*sin(2*PI*%.2f*t+%d)*(0.55+0.45*sin(2*PI*%.3f*t+%d))' % (amp, f, i + ph, lfo, i * 2 + ph)
                        for i, (amp, f, lfo) in enumerate(zip((.10, .07, .05, .035, .02), fs, (.06, .045, .08, .033, .11))))
    L, R = ch((55, 82.41, 110, 164.81, 246.94), 0), ch((55.2, 82.6, 110.3, 165.1, 247.3), 1)
    fx = (f'[1]lowpass=f=300,volume=0.35,pan=stereo|c0=c0|c1=c0[n];[2][n]amix=inputs=2:normalize=0,'
          f'aecho=0.8:0.7:120|260:0.35|0.25,afade=t=in:d=2,afade=t=out:st={max(d - 3, 0):.2f}:d=3,'
          f'loudnorm=I=-20:TP=-2[a]')
    return ['-f', 'lavfi', '-i', f'anoisesrc=color=brown:amplitude=0.25:d={d:.2f}:r=48000',
            '-f', 'lavfi', '-i', f"aevalsrc='{L}|{R}':s=48000:d={d:.2f}",
            '-filter_complex', fx, '-map', '0:v', '-map', '[a]', '-c:a', 'aac', '-b:a', '160k', '-shortest']

cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
       *([] if a.mute else pad_args(total)),
       '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', a.out]
ff = None if a.preview else subprocess.Popen(cmd, stdin=subprocess.PIPE)
if a.preview: a.stills = a.stills or a.out
if a.stills: os.makedirs(a.stills, exist_ok=True)
snap = {i: starts[i] + s.dur - T - .45 for i, s in enumerate(S)}
frames = [round(v * FPS) for v in snap.values()] if a.preview else range(int(total * FPS))
for n in frames:
    t = n / FPS
    i = max(j for j in range(len(S)) if starts[j] <= t)
    fr = S[i].frame(t - starts[i])
    if i > 0 and t - starts[i] < T:  # dentro da transição
        fr = wipe(S[i - 1].frame(t - starts[i - 1]), fr, (t - starts[i]) / T)
    out = (np.clip(fr, 0, 1) * 255).astype(np.uint8)
    if a.stills and any(abs(t - v) < .5 / FPS for v in snap.values()):
        cv2.imwrite(os.path.join(a.stills, f'cena{i + 1:02d}.jpg'), out, [cv2.IMWRITE_JPEG_QUALITY, 94])
    if ff: ff.stdin.write(out.tobytes())
if ff: ff.stdin.close(); ff.wait()
print(f'{a.out}: {total:.1f}s, {len(S)} cenas')
