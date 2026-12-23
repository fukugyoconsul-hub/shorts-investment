# 本物の値動きを、本編と同じ白地・赤青のローソク足で描く。CSV は 日時,始値,高値,安値,終値（先頭が # の行は飛ばす）
from cliplib import *


class Real:
    def __init__(s, csv, period=0, unit='円'):
        s.unit = unit; s.a = np.array([[float(x) for x in l.split(',')[1:5]] for l in open(csv, encoding='utf-8') if l.strip() and not l.startswith('#')]); s.ma = np.full(len(s.a), np.nan)
        if period: s.ma[period - 1:] = np.convolve(s.a[:, 3], np.ones(period) / period, 'valid')
    def draw(s, im, y0, h, i0, i1, now, gap=0):
        q = s.a[int(i0):int(i1) + 1]; lo, hi = q[:, 2].min(), q[:, 1].max(); m = (hi - lo) * .10; lo, hi = lo - m, hi + m
        SS = 2; L = Image.new('RGB', (W * SS, h * SS), '#ffffff'); d = ImageDraw.Draw(L); pw = W * SS; s.k = pw / (i1 + gap - i0 + 1); s.i0, s.lo, s.hi, s.y0, s.h, s.SS = i0, lo, hi, y0, h, SS
        X = lambda i: (i - i0 + .5) * s.k; Y = lambda v: (hi - v) / (hi - lo) * h * SS; r = (hi - lo) / 4; st = 10 ** math.floor(math.log10(r)); st *= 5 if r / st >= 5 else 2 if r / st >= 2 else 1; v = math.ceil(lo / st) * st; dec = max(0, -math.floor(math.log10(st)))
        while v < hi: d.line((0, Y(v), pw, Y(v)), fill='#dfe4ee', width=2); (Y(v) > 40 * SS) and d.text((pw - 14, Y(v) - 4), f'{v:,.{dec}f}{s.unit}', font=font(27 * SS), fill='#8a94a8', anchor='rs'); v += st
        bw = max(1, s.k * .32); n = int(now); fr = now - n
        for i in range(max(0, int(i0) - 1), min(len(s.a) - 1, n) + 1):
            o, hh, ll, c = s.a[i]
            if i == n and 0 < fr < 1: c = o + (c - o) * fr; hh = max(o, c); ll = min(o, c)
            col = '#e02828' if c >= o else '#2238d8'; x = X(i); d.line((x, Y(hh), x, Y(ll)), fill=col, width=max(2, int(s.k * .14))); a, b = sorted((Y(o), Y(c))); d.rectangle((x - bw, a, x + bw, max(b, a + 2)), fill=col)
        P = [(X(i), Y(s.ma[i])) for i in range(max(0, int(i0) - 2), min(len(s.a) - 1, n) + 1) if s.ma[i] == s.ma[i]]
        if len(P) > 1: d.line(P, fill='#00a24a', width=7 * SS, joint='curve')
        im.paste(L.resize((W, h), Image.LANCZOS), (0, y0))
    def pt(s, i, v): return ((i - s.i0 + .5) * s.k / s.SS, (s.hi - v) / (s.hi - s.lo) * s.h + s.y0)
