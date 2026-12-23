# 横動画の切り抜きショートの共通部品（文字・画面・音）。手本は合格した6本（2026-12-23〜24）。クラウド・手元の両方で動く
import re, os, sys, math, json, wave, subprocess, functools, pathlib, io
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

CLIPS = pathlib.Path(__file__).resolve().parent.parent   # neko/clips
sys.path.insert(0, str(CLIPS.parent / 'build'))
from env import FF, FFPROBE, FONT_BOLD, FONT_LABEL       # 太字: クラウド＝Noto Sans CJK JP Black／手元＝HG創英角ゴシックUB
W, H, FPS, SR = 1080, 1920, 30, 44100
COL = {'w': '#ffffff', 'y': '#ffe100', 'r': '#ff3b30', 'g': '#38e07b', 'b': '#59b8ff', 'k': '#111111', 'o': '#ff9d00'}


@functools.lru_cache(None)
def font(size, idx=None):
    return ImageFont.truetype(FONT_BOLD, size, index=(2 if 'HGRSGU' in FONT_BOLD else 0) if idx is None else idx)


@functools.lru_cache(600)
def text(s, size, sw=10, base='w', stroke='#000000', lh=1.22, shadow=True):
    """{y|黄色} のように色を付けられる。複数行は中央ぞろえ"""
    f = font(size); lines = []
    for ln in s.split('\n'):
        runs = [(m.group(1) or base, m.group(2) if m.group(1) else m.group(3)) for m in re.finditer(r'\{(\w)\|([^}]*)\}|([^{]+)', ln)]
        lines.append((runs, sum(f.getlength(t) for _, t in runs)))
    pad = sw + 14; w = int(max(l for _, l in lines)) + pad * 2; lhp = int(size * lh); h = lhp * len(lines) + pad * 2
    im = Image.new('RGBA', (w, h)); d = ImageDraw.Draw(im)
    for ps in (0, 1):
        for i, (runs, l) in enumerate(lines):
            x = (w - l) / 2; y = pad + i * lhp + lhp / 2 + size * .37   # 基準線の位置（フォントが違っても文字の中心がそろう）
            for c, t in runs:
                if ps == 0: d.text((x, y + (6 if shadow else 0)), t, font=f, fill=stroke, stroke_width=sw, stroke_fill=stroke, anchor='ls'); d.text((x, y), t, font=f, fill=stroke, stroke_width=sw, stroke_fill=stroke, anchor='ls')
                else: d.text((x, y), t, font=f, fill=COL.get(c, c), anchor='ls')
                x += f.getlength(t)
    return im


def put(im, sp, cx, cy, scale=1.0, alpha=1.0, anchor='c'):
    if alpha <= 0 or scale <= 0: return
    if abs(scale - 1) > .004: sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))), Image.BICUBIC)
    if alpha < 1: sp = sp.copy(); sp.putalpha(sp.getchannel('A').point(lambda v: int(v * alpha)))
    x = int(cx - (sp.width / 2 if anchor[0] == 'c' else 0 if anchor[0] == 'l' else sp.width)); im.alpha_composite(sp, (max(-0, x), int(cy - sp.height / 2))) if x >= 0 and cy - sp.height / 2 >= 0 else im.paste(sp, (x, int(cy - sp.height / 2)), sp)


def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def outc(x): x = min(1, max(0, x)); return 1 - (1 - x) ** 3
def pop(t, d=.22):
    """0→1.08→1 のぽんと出る動き"""
    if t < 0: return 0
    if t > d: return 1
    x = t / d; return .72 + .36 * outc(x * 1.4) if x < .7 else 1.08 - .08 * ease((x - .7) / .3)
def lerp(a, b, x): return a + (b - a) * x


@functools.lru_cache(8)
def grad(c0, c1):
    a = np.array([int(c0[i:i + 2], 16) for i in (1, 3, 5)], float); b = np.array([int(c1[i:i + 2], 16) for i in (1, 3, 5)], float)
    y = np.linspace(0, 1, H)[:, None, None]; return Image.fromarray(np.broadcast_to(a + (b - a) * y, (H, W, 3)).astype(np.uint8)).convert('RGBA')


@functools.lru_cache(64)
def rrect(w, h, r, fill, outline=None, ow=0):
    im = Image.new('RGBA', (w * 2, h * 2)); ImageDraw.Draw(im).rounded_rectangle((ow, ow, w * 2 - 1 - ow, h * 2 - 1 - ow), r * 2, fill=fill, outline=outline, width=ow * 2); return im.resize((w, h), Image.LANCZOS)


@functools.lru_cache(40)
def still(p): return Image.open(p).convert('RGB')


class Cam:
    """静止画の一部を枠に映す。box は元画像の座標（中心x, 中心y, 幅）。ref＝座標を測ったときの画像の幅（高画質版に差し替えても同じ座標で使える）"""
    def __init__(s, img, a, b=None, w=1080, h=700, ref=None): s.i, s.a, s.b, s.w, s.h = img, a, b or a, w, h; s.f = still(img).width / ref if ref else 1
    def view(s, x):
        x = ease(x); return [lerp(p, q, x) for p, q in zip(s.a, s.b)]
    def draw(s, im, y, x, bg='#ffffff'):
        cx, cy, cw = s.view(x); ch = cw * s.h / s.w; box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2); src = still(s.i)
        r = src.transform((s.w, s.h), Image.AFFINE, (cw * s.f / s.w, 0, box[0] * s.f, 0, ch * s.f / s.h, box[1] * s.f), resample=Image.BICUBIC, fillcolor=bg); im.paste(r, (0, y))
        s.k = s.w / cw; s.o = box[0], box[1], y
    def pt(s, x, y): return ((x - s.o[0]) * s.k, (y - s.o[1]) * s.k + s.o[2])


@functools.lru_cache(16)
def blurbg(p, dark=.62, tint='#000000'):
    """写真そのものをぼかして暗くした全面の下地"""
    a = still(p); k = max(W / a.width, H / a.height); a = a.resize((int(a.width * k / 8) + 1, int(a.height * k / 8) + 1), Image.BOX); x = (a.width - W // 8) // 2
    a = a.crop((x, 0, x + W // 8, H // 8)).filter(ImageFilter.GaussianBlur(5)).resize((W, H), Image.BICUBIC); return Image.blend(a, Image.new('RGB', (W, H), tint), dark).convert('RGBA')


def shot(p, a, b, x, y=370, h=720, dark=.62, tint='#000000', line='#ffffff'):
    """写真の場面：ぼかした下地＋写真の枠（ゆっくり寄る）。im, cam を返す"""
    im = blurbg(p, dark, tint).copy(); c = Cam(p, a, b, W, h); c.draw(im, y, x, '#000000'); d = ImageDraw.Draw(im); d.rectangle((0, y - 6, W, y), fill=line); d.rectangle((0, y + h, W, y + h + 6), fill=line); return im, c


def tag(im, s, x, y, t=1, size=54, fill='#e60012', col='w'):
    """左上の小さな見出し"""
    sp = text(s, size, 0, col, shadow=False); w = sp.width + 24; put(im, rrect(w, int(size * 1.62), 14, fill, '#ffffff', 4), x + w / 2, y, pop(t)); put(im, sp, x + w / 2, y, pop(t))


def ellipse(im, c, rx, ry, prog=1, col='#ff2020', w=12):
    """手で囲むように赤丸を描く"""
    if prog <= 0: return
    S = 2; L = Image.new('RGBA', (int(rx * 2 + 60) * S, int(ry * 2 + 60) * S)); d = ImageDraw.Draw(L)
    d.arc((20 * S, 20 * S, L.width - 20 * S, L.height - 20 * S), -100, -100 + 360 * min(1, prog), fill='white', width=(w + 8) * S); d.arc((24 * S, 24 * S, L.width - 24 * S, L.height - 24 * S), -100, -100 + 360 * min(1, prog), fill=col, width=w * S)
    L = L.resize((L.width // S, L.height // S), Image.LANCZOS); im.paste(L, (int(c[0] - L.width / 2), int(c[1] - L.height / 2)), L)


def arrow(im, x, y, size, col='#ff2020', ang=0):
    S = 2; n = int(size * 1.6); L = Image.new('RGBA', (n * S, n * S)); d = ImageDraw.Draw(L); c = n * S / 2; k = size * S
    P = [(-.5, -.17), (.08, -.17), (.08, -.4), (.55, 0), (.08, .4), (.08, .17), (-.5, .17)]; P = [(c + p[0] * k, c + p[1] * k) for p in P]
    d.polygon(P, fill=col); d.line(P + [P[0], P[1]], fill='white', width=6 * S, joint='curve'); L = L.rotate(-ang, resample=Image.BICUBIC).resize((n, n), Image.LANCZOS); im.paste(L, (int(x - n / 2), int(y - n / 2)), L)


def caption(im, caps, t, y=1290, size=76):
    for a, b, s in caps:
        if a <= t < b: sp = text(s, size, 12); k = min(1, 910 / sp.width); put(im, sp, 505, y, k * pop(t - a, .16)); break  # 右端はいいねボタンと重なるので空ける


def rays(im, cy, t, col, n=24):
    """集中線（下地になじむ色を渡す）"""
    d = ImageDraw.Draw(im)
    for i in range(n): a = i * 360 / n + t * 12; d.pieslice((W / 2 - 1500, cy - 1500, W / 2 + 1500, cy + 1500), a, a + 180 / n, fill=col)


_eb = {}
def endcard(im, t, q, sub, thumb):
    """最後の案内。残した疑問 → 本編のサムネ → 続きは本編で → 左下のボタン（関連動画）。本編の時刻は出さない（最初から見てほしいため。2026-12-23 ユーザー指示）"""
    if 'b' not in _eb: _eb['b'] = Image.blend(im.convert('RGB').resize((135, 240), Image.BILINEAR).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BICUBIC), Image.new('RGB', (W, H)), .6)
    if 'th' not in _eb: b = Image.new('RGBA', (836, 474), '#ffffff'); b.paste(still(thumb).resize((820, 458), Image.LANCZOS), (8, 8)); _eb['th'] = b
    im.paste(Image.blend(im.convert('RGB'), _eb['b'], min(1, t / .25)))
    sp = text(q, 100, 14); put(im, sp, W / 2, 330, min(1, 1010 / sp.width) * pop(t - .1))
    if t > .8: put(im, _eb['th'], W / 2, 715, pop(t - .8))
    if t > 1.1:
        k = pop(t - 1.1); put(im, rrect(836, 190, 40, '#e60012', '#ffffff', 6), W / 2, 1075, k); put(im, text('続きは{y|本編}で！', 104, 0, shadow=False), W / 2, 1071, k)
    if t > 1.7: s2 = text(sub, 56, 9); put(im, s2, 505, 1235, min(1, 910 / s2.width), min(1, (t - 1.7) / .25))
    if t > 2.0:
        dy = 14 * math.sin((t - 2) * 2 * math.pi * 1.4); arrow(im, 165, 1420 + dy, 170, '#ffe100', 90); put(im, text('{y|左下のボタン}から\n本編が見られます', 62, 10), 570, 1395, 1, min(1, (t - 2) / .25))


# ---- 音 ----
def tone(f, d, dec=8, h=(1, .4, .15)): x = np.arange(int(SR * d)) / SR; return sum(a * np.sin(2 * np.pi * f * (i + 1) * x) for i, a in enumerate(h)) * np.exp(-dec * x)
def sfx(n):
    rng = np.random.default_rng(3)
    if n == 'pop': x = np.arange(int(SR * .12)) / SR; return .5 * np.sin(2 * np.pi * (520 * x + 1900 * x * x)) * np.exp(-28 * x)
    if n == 'coin': a = tone(1568, .5, 9); b = tone(2093, .6, 8); o = np.zeros(int(SR * .7)); o[:len(a)] += a; o[int(SR * .07):int(SR * .07) + len(b)] += b; return .28 * o
    if n == 'whoosh': x = np.arange(int(SR * .4)) / SR; z = rng.standard_normal(len(x)); z = np.convolve(z, np.ones(24) / 24, 'same'); return 1.1 * z * np.sin(np.pi * x / .4) ** 2
    if n == 'boom': x = np.arange(int(SR * 1.1)) / SR; return .95 * np.sin(2 * np.pi * (70 * x - 14 * x * x)) * np.exp(-4 * x) + .15 * np.convolve(rng.standard_normal(len(x)), np.ones(60) / 60, 'same') * np.exp(-6 * x) * 6
    if n == 'buzz': x = np.arange(int(SR * .45)) / SR; return .22 * np.sign(np.sin(2 * np.pi * 118 * x)) * np.exp(-3 * x)
    if n == 'ok': return np.concatenate([.25 * tone(880, .09, 6), .28 * tone(1318, .5, 7)])


@functools.lru_cache(4)
def pcm(p):
    """音のファイルを丸ごと読む（ステレオ・44.1kHz）"""
    r = subprocess.run([FF, '-nostdin', '-v', 'error', '-i', str(p), '-vn', '-ar', str(SR), '-ac', '2', '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(r, np.float32).reshape(-1, 2)


def tempo(x, k):
    """声の高さを変えずに速くする"""
    if abs(k - 1) < 1e-3: return x.copy()
    r = subprocess.run([FF, '-nostdin', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-af', f'atempo={k}', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], input=x.astype(np.float32).tobytes(), capture_output=True).stdout
    return np.frombuffer(r, np.float32).reshape(-1, 2).copy()


def rmsdb(x): m = np.abs(x).max(1) > .01; return 20 * np.log10(np.sqrt((x[m] ** 2).mean()) + 1e-9) if m.any() else -90


