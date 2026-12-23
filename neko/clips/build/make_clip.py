# 台本（clips/scripts/<id>.json）から、横動画の切り抜きショートを作る。書式と考え方は clips/GUIDE.md
#   python -X utf8 clips/build/make_clip.py <台本> --check          … 決まりを守れているか確かめるだけ
#   python -X utf8 clips/build/make_clip.py <台本> --snap [秒,秒,…]  … コマ一覧だけ作る（clips/renders/<id>_snap.jpg。速い）
#   python -X utf8 clips/build/make_clip.py <台本>                  … 書き出し（clips/renders/<id>.mp4・_thumbnail.png・_sheet.jpg）と音の検査
import sys, re, json, math, os, pathlib, subprocess, importlib.util, unicodedata
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from cliplib import *
import cliplib
BANK, OUT, DATA = CLIPS / 'bank', CLIPS / 'renders', CLIPS / 'bank' / 'common'
NEKO = CLIPS.parent
Y0, PH = 370, 720                       # 画面の枠（上の題名と下の字幕のあいだ）
LINE = {'photo': '#ffffff', 'slide': '#ffe100'}


def nums(t): return set(re.findall(r'\d+(?:\.\d+)?', unicodedata.normalize('NFKC', t).replace(',', '')))
def plain(t): return re.sub(r'\{\w\|([^}]*)\}', r'\1', t or '')


class Clip:
    def __init__(s, path):
        s.path = pathlib.Path(path); s.j = j = json.loads(s.path.read_text(encoding='utf-8')); s.id = j['id']; s.dir = BANK / str(j['src'])
        s.bank = json.loads((s.dir / 'bank.json').read_text(encoding='utf-8')); s.P = {p['n']: p for p in s.bank['phrases']}; s.silent = bool(j.get('silent')); s.tempo = 1 if s.silent else j.get('tempo', 1.1)
        s.pieces, s.at, s.B = [], {}, []; t = .12
        for i, b in enumerate(j['beats']):
            B = dict(b=b, t0=t if i else 0, caps=[], i=i, used=[])
            for k, x in enumerate(b.get('say', [])):
                n, cap = x[0], x[1]
                if s.silent: B['caps'].append([t, t + n, cap]); s.at[f'{i}:c{k + 1}'] = t; t += n; continue
                a, z = (n if isinstance(n, list) else [n, n]); st = t
                for m in range(a, z + 1):
                    p = s.P[m]; q0, q1 = p['t0'] - .03, p['t1'] + .07; s.pieces.append((q0, q1, t)); s.at[m] = t; t += (q1 - q0) / s.tempo; B['used'].append(m); last = k == len(b['say']) - 1 and m == z
                    t += b.get('gap', .2) if last else (.18 if p['text'].endswith(('。', '？', '！')) else .06)
                s.at[f'{i}:c{k + 1}'] = st; B['caps'].append([st, t, cap])
            B['say1'] = t
            if b.get('count'): B['count'] = (t, b['count']); t += b['count'] * .8 + .25
            B['t1'] = t; s.B.append(B)
        s.E = t; s.dur = t + j.get('end_sec', 6.0); s.py = None; f = CLIPS / 'custom' / f'{s.id}.py'
        if f.exists(): sp = importlib.util.spec_from_file_location('custom_' + s.id, f); s.py = importlib.util.module_from_spec(sp); sp.loader.exec_module(s.py)

    # ---- 時刻 ----
    def T(s, B, a, d=0.0):
        """at の書き方: 句の番号 13／[13, 0.4]＝その0.4秒後／"c2"＝その場面の2つめの字幕／0.8（小数）＝場面の頭からの秒"""
        if a is None: return B['t0'] + d
        if isinstance(a, list): return s.T(B, a[0]) + a[1]
        if isinstance(a, str): return s.at[f"{B['i']}:{a}"]
        if isinstance(a, float): return B['t0'] + a
        return s.at[a]

    # ---- 絵 ----
    def slide(s, n): return str(s.dir / 'slides' / f'{n:03d}.jpg')
    def box(s, n): return s.bank['content'].get(str(n)) or [0, 0, 1920, 1080]
    def view(s, box, h):
        x0, y0, x1, y1 = box; cw = max(x1 - x0, (y1 - y0) * W / h); return ((x0 + x1) / 2, (y0 + y1) / 2, cw)
    def seq(s, B, sh):
        """場面の中でスライドを切り替える順番 [(秒, スライド)]。auto は、本編でその言葉のときに映っていたもの"""
        v = sh.get('slide', 'auto')
        if isinstance(v, int): return [(B['t0'], v)]
        if isinstance(v, list): return [(B['t0'] if k == 0 else s.T(B, a), n) for k, (a, n) in enumerate(v)]
        out = []
        for m in B['used']:
            S = s.P[m]['slides']; d = (s.P[m]['t1'] - s.P[m]['t0']) / s.tempo
            for k, n in enumerate(S):
                if not out or out[-1][1] != n: out.append((B['t0'] if not out else s.at[m] + d * k / len(S), n))
        if not out: raise SystemExit(f"場面{B['i'] + 1}: 映っていたスライドが分からないので slide に番号を書く")
        return out

    def picture(s, im, B, t):
        """場面の主役の絵を描き、スライドの座標→画面の座標の変換（cam）を返す"""
        b = B['b']; sh = b.get('show', {}); h = sh.get('h', PH); y = sh.get('y', Y0); x = (t - B['t0']) / max(.1, B['t1'] - B['t0']); d = ImageDraw.Draw(im); key = (s.id, B['i'])
        if 'py' in sh: return getattr(s.py, sh['py'])(im, t, t - B['t0'], s, B)
        if 'chart' in sh: return s.chart(im, B, sh['chart'], t, y, h)
        if 'img' in sh or 'slide' in sh or not (set(sh) & {'card', 'choice', 'bars'}):
            if 'img' in sh: p = str(CLIPS / 'img' / sh['img']); W0, H0 = still(p).size; fb = [0, 0, W0, H0]
            else:
                q = s.seq(B, sh); p = s.slide([n for a, n in q if t >= a - .04 or a == B['t0']][-1]); bs = [s.box(n) for _, n in q]; fb = [min(z[0] for z in bs) - 24, min(z[1] for z in bs) - 24, max(z[2] for z in bs) + 24, max(z[3] for z in bs) + 24]
            a = sh.get('box') or fb
            iw, ih = still(p).size; a = [max(0, a[0]), max(0, a[1]), min(iw, a[2]), min(ih, a[3])]; full = 'box' not in sh and max(a[2] - a[0], (a[3] - a[1]) * W / h) * h / W > ih   # 横いっぱいのスライド・写真は、帯を細くして全体を見せる
            if full: a = [0, 0, iw, ih]
            if (sh.get('box') or full) and not sh.get('to'): h1 = int(min(h, max(300, W * (a[3] - a[1]) / (a[2] - a[0])))); y += (h - h1) // 2; h = h1   # 横長の範囲は、帯を細くして余計な所を映さない
            B['y'] = y
            def inside(v): cw = min(v[2], iw, ih * W / h); ch = cw * h / W; return min(max(v[0], cw / 2), iw - cw / 2), min(max(v[1], ch / 2), ih - ch / 2), cw   # スライドの外を映さない
            v1 = inside(s.view(a, h)); v0 = inside((v1[0], v1[1], v1[2] * 1.07)); v0 = v0 if v0[2] > v1[2] * 1.02 else (v1[0], v1[1], v1[2] * .94)
            if sh.get('to'): v0, v1 = v1, inside(s.view(sh['to'], h))
            im.paste(blurbg(p, sh.get('dark', .66)), (0, 0)); c = Cam(p, v0, v1, W, h); k = (t - s.T(B, sh.get('to_at'), .15)) / (sh.get('to_sec', .8) if sh.get('to') else max(.1, B['t1'] - B['t0'])); c.draw(im, y, k, sh.get('fill', '#0a3a26')); B['h'] = h; col = LINE['photo' if sh.get('photo') else 'slide']; d.rectangle((0, y - 8, W, y), fill=col); d.rectangle((0, y + h, W, y + h + 8), fill=col); return c
        bgp = sh.get('bg') or s.seq(B, {})[0][1]; im.paste(blurbg(s.slide(bgp), .74, '#04102a'), (0, 0))
        if 'card' in sh: s.card(im, B, sh['card'], t)
        if 'choice' in sh: s.choice(im, B, sh['choice'], t)
        if 'bars' in sh: s.bars(im, B, sh['bars'], t)
        return None

    def card(s, im, B, c, t):
        """箇条書きの札。rows: [[at, "文字"], …]"""
        R = c['rows']; g = min(190, 760 // len(R)); y = 740 - g * (len(R) - 1) / 2
        if c.get('title'): sp = text(c['title'], 66, 10); put(im, sp, W / 2, y - g / 2 - 90, min(1, 1010 / sp.width), 1)
        for i, (a, tx) in enumerate(R):
            q = t - s.T(B, a)
            if q < 0: continue
            k = outc(q / .3); hot = c.get('hot') is not False and i == max(j for j, (z, _) in enumerate(R) if t >= s.T(B, z)); put(im, rrect(1000, g - 24, 26, '#7a1020' if hot else '#0d1b3d', '#ffe100' if hot else '#5a6b99', 6), W / 2 - 80 * (1 - k), y + i * g, 1, k); sp = text(tx, 74, 9); put(im, sp, W / 2 - 80 * (1 - k), y + i * g, min(1, 950 / sp.width), k)

    def choice(s, im, B, c, t):
        """二択の札。items: [["A", "無条件で\\n100万円もらえる"], …]  at: 出す時（1つずつ）  win: 光らせる札  win_at"""
        n = len(c['items']); h = 330 if n == 2 else 226; g = 30; y = 730 - (h + g) * (n - 1) / 2; at = c.get('at', [None] * n); win = c.get('win'); won = win and t >= s.T(B, c.get('win_at'))
        for i, (nm, tx) in enumerate(c['items']):
            q = t - s.T(B, at[i], i * .18) if at[i] is not None or B['i'] else 9
            if q < 0: continue
            k = pop(q); hot = won and win == nm; col = ['#c2122e', '#1650c8', '#14803c'][i % 3]; yy = y + i * (h + g); put(im, rrect(1010, h, 34, col if not won or hot else '#3a3f4a', '#ffe100' if hot else '#ffffff', 12 if hot else 6), W / 2, yy, k * (1.03 if hot else 1)); put(im, rrect(150, 150, 75, '#ffffff'), 135, yy, k); put(im, text('{k|' + nm + '}', 104, 0, shadow=False), 135, yy, k); sp = text(tx, 84, 8, shadow=False); put(im, sp, 622, yy, min(1, 740 / sp.width, (h - 30) / sp.height) * k)

    def bars(s, im, B, c, t):
        """数字の比べ。items: [["名前", 数, "表示"], …]。棒の長さは実際の比率"""
        I = c['items']; mx = max(v for _, v, _ in I); g = min(210, 700 // len(I)); y = 740 - g * (len(I) - 1) / 2
        if c.get('title'): sp = text(c['title'], 66, 10); put(im, sp, W / 2, y - g / 2 - 90, min(1, 1010 / sp.width))
        for i, (nm, v, lab) in enumerate(I):
            q = t - s.T(B, (c.get('at') or [None] * len(I))[i], .12 + i * .3)
            if q < 0: continue
            k = outc(q / .4); yy = y + i * g; hot = v == mx; put(im, rrect(1000, g - 22, 24, '#0d1b3d', '#ffe100' if hot else '#5a6b99', 5), W / 2, yy, 1, k); sp = text(nm, 54, 7); put(im, sp, 75 + sp.width * min(1, 860 / sp.width) / 2, yy - g * .2, min(1, 860 / sp.width), k)
            w = max(14, int(560 * v / mx * outc((q - .1) / .8))); d = ImageDraw.Draw(im); d.rounded_rectangle((80, yy + 6, 80 + w, yy + 60), 10, fill='#ffe100' if hot else '#8fa3d6'); sp = text(lab, 58, 8, 'y' if hot else 'w'); put(im, sp, min(80 + w + 18 + sp.width / 2, 1030 - sp.width / 2), yy + 33, 1, k)

    def chart(s, im, B, c, t, y, h):
        """本物の値動き。data: bank/common のCSV名  range: [左の足, 右の足]  draw: [描き始め, 描き終わり]（足が伸びていく） ma: 移動平均の期間  hline: 価格"""
        from realchart import Real
        k = (c['data'], c.get('ma', 0))
        if k not in _R: _R[k] = Real(DATA / (c['data'] + '.csv'), c.get('ma', 0), c.get('unit', '円'))
        r = _R[k]; B['y'], B['h'] = y, h; im.paste(grad('#0b1f4d', '#143a86'), (0, 0)); i0, i1 = c['range']; a, z = c.get('draw', [i1, i1]); now = lerp(a, z, min(1, max(0, (t - s.T(B, c.get('at'), .1)) / c.get('sec', max(.5, B['say1'] - B['t0'] - .4))))); r.draw(im, y, h, i0, i1, now, gap=c.get('gap', 2)); d = ImageDraw.Draw(im); d.rectangle((0, y - 8, W, y), fill='#ffe100'); d.rectangle((0, y + h, W, y + h + 8), fill='#ffe100'); return r

    def band(s, B, bad):
        """印がスライドの映っている範囲に入っているか"""
        M = B['b'].get('marks', []); sh = B['b'].get('show', {})
        if not M or 'py' in sh: return
        im = Image.new('RGBA', (W, H)); 
        for m in M:
            t0 = s.T(B, m.get('at')); t1 = s.T(B, m['until']) if m.get('until') is not None else B['t1']
            for t in (t0 + .4, t1 - .1):
                cam = s.picture(im, B, t)
                if cam is None: bad.append(f"場面{B['i'] + 1}: 印（marks）は、スライド・画像・チャートの場面だけで使える"); return
                P = [cam.pt(m['x'], m['y'])] + ([cam.pt(m['x1'], m.get('y1', m['y']))] if 'x1' in m else [])
                if any(not (-6 <= x <= W + 6 and B['y'] - 6 <= y <= B['y'] + B['h'] + 6) for x, y in P): bad.append(f"場面{B['i'] + 1}の印 {m['type']}（{m['x']}, {m['y']}）: {t:.1f}秒に枠の外へ出ている（座標は bank.py slide で測る）"); break

    def marks(s, im, B, cam, t):
        """丸・矢印・枠・札。座標はスライドの座標（1920×1080）。chart のときは x＝足の番号、y＝価格"""
        for m in B['b'].get('marks', []):
            q = t - s.T(B, m.get('at')); u = m.get('until')
            if q < 0 or (u is not None and t >= s.T(B, u)): continue
            ty = m['type']; col = COL.get(m.get('col', 'r'), m.get('col')); x, y = cam.pt(m['x'], m['y']); f = getattr(cam, 'k', 1) if not hasattr(cam, 'SS') else 1
            if ty == 'circle': ellipse(im, (x, y), m.get('rx', 90) * f, m.get('ry', 50) * f, q / .35, col)
            elif ty == 'arrow':   # 矢印の先が (x, y) を指す。from: 上・下・左・右
                sz = m.get('size', 130); dx, dy, ang = {'上': (0, -1, 90), '下': (0, 1, -90), '左': (-1, 0, 0), '右': (1, 0, 180)}[m.get('from', '左')]; w = 10 * math.sin(t * 9); arrow(im, x + dx * (sz * .62 + w), y + dy * (sz * .62 + w), sz * min(1, pop(q)), col, ang)
            elif ty == 'box': x1, y1 = cam.pt(m['x1'], m['y1']); k = outc(q / .25); d = ImageDraw.Draw(im); e = 26 * (1 - k); d.rounded_rectangle((x - e, y - e, x1 + e, y1 + e), 14, outline='#ffffff', width=16); d.rounded_rectangle((x - e + 3, y - e + 3, x1 + e - 3, y1 + e - 3), 12, outline=col, width=10)
            elif ty == 'under': x1, y1 = cam.pt(m['x1'], m['y']); k = outc(q / .35); d = ImageDraw.Draw(im); d.line((x, y, x + (x1 - x) * k, y), fill='#ffffff', width=16); d.line((x, y, x + (x1 - x) * k, y), fill=col, width=9)
            elif ty == 'label': sp = text(m['text'], m.get('size', 56), 0, m.get('tcol', 'w'), shadow=False); w = sp.width + 20; xx = min(max(x, w / 2 + 12), W - w / 2 - 12); put(im, rrect(w, int(sp.height + 8), 16, col, '#ffffff', 5), xx, y, pop(q)); put(im, sp, xx, y, pop(q))
            elif ty == 'text': sp = text(m['text'], m.get('size', 90), 13, m.get('col', 'y')); put(im, sp, min(max(x, sp.width / 2 + 8), W - sp.width / 2 - 8), y, pop(q))
            elif ty == 'cross': k = min(1, q / .2); r = m.get('rx', 120) * f; d = ImageDraw.Draw(im); [d.line((x - r, y - r * a, x - r + 2 * r * k, y - r * a + 2 * r * a * k), fill=cc, width=ww) for ww, cc in ((34, '#ffffff'), (22, col)) for a in (1, -1)]
            else: raise SystemExit(f'知らない印: {ty}')

    def bigs(s, im, B, t):
        """字幕の上に出す大きな文字・数字。出ていれば True（字幕を下げる）"""
        on = False
        for g in (B['b'].get('big') if isinstance(B['b'].get('big'), list) else [B['b']['big']] if B['b'].get('big') else []):
            q = t - s.T(B, g.get('at')); u = g.get('until')
            if q < 0 or (u is not None and t >= s.T(B, u)): continue
            on = True; sz = g.get('size', 150)
            if 'to' in g: v = lerp(g.get('from', 0), g['to'], ease(q / g.get('sec', .8))); f = lambda z: g['fmt'].replace('%s', f"{z:,.{g.get('dec', 0)}f}"); sp = text(f(v), sz, 18); k = min(1, 1020 / text(f(g['to']), sz, 18).width) * (1 + .1 * math.exp(-6 * (q - .8)) * math.cos(18 * (q - .8)) if q > .8 else 1)
            else: sp = text(g['text'], sz, 18); k = min(1, 1020 / sp.width) * pop(q)
            put(im, sp, W / 2, g.get('y', 1210), k)
        return on

    def header(s, im):
        a, b = s.j['header']; sp = text(a, 58, 8); put(im, sp, W / 2, 166, min(1, 1020 / sp.width)); sp = text(b, 92, 12); put(im, sp, W / 2, 262, min(1, 1020 / sp.width))

    def hook(s, im, B, t):
        """冒頭（サムネイルにもなる）。lines: 上の1〜2行  num/big: 大きな数字  pill: 赤い帯  extra: その下の1行"""
        k = s.j['hook']; L = k['lines']; ys = [270] if len(L) == 1 else [152, 270]
        for i, l in enumerate(L): sp = text(l, [82, 128][i] if len(L) == 2 else 128, [11, 16][i] if len(L) == 2 else 16); put(im, sp, W / 2, ys[i], min(1, 1030 / sp.width))
        y = 1210
        if k.get('big'): B2 = dict(B, b=dict(big=dict(k['big'], y=y))); s.bigs(im, B2, t); y += 185
        if k.get('pill') and t >= s.T(B, k.get('pill_at', 1.2)): q = pop(t - s.T(B, k.get('pill_at', 1.2))); sp = text(k['pill'], 80, 0, shadow=False); f = min(1, 880 / sp.width); put(im, rrect(int(sp.width * f) + 70, 140, 30, '#e60012', '#ffffff', 6), 505, y, q); put(im, sp, 505, y, q * f); y += 145
        if k.get('extra') and t >= s.T(B, k.get('extra_at', 2.0)): sp = text(k['extra'], 78, 12); put(im, sp, 505, y + 10, min(1, 910 / sp.width) * pop(t - s.T(B, k.get('extra_at', 2.0))))

    def frame(s, t):
        B = next((b for b in reversed(s.B) if t >= b['t0'] - (.05 if b['i'] else 1)), s.B[0]); tt = min(t, s.E - .01); im = Image.new('RGBA', (W, H), '#000000'); cam = s.picture(im, B, tt)
        if cam is not None: s.marks(im, B, cam, tt)
        b = B['b']; hk = B['i'] == 0
        if hk: s.hook(im, B, tt)
        else: s.header(im)
        if b.get('tag'): g = b['tag'] if isinstance(b['tag'], dict) else {'text': b['tag']}; q = tt - s.T(B, g.get('at')); q >= 0 and tag(im, g['text'], 26, g.get('y', B.get('y', b.get('show', {}).get('y', Y0)) + 4), q, g.get('size', 50), g.get('fill', '#e60012'))
        on = False if hk else s.bigs(im, B, tt); cy = 1395 if on else 1300
        if not hk or s.j['hook'].get('caption'): caption(im, [c for c in B['caps'] if c[2]], tt, 1560 if hk else cy, 84)
        if b.get('note'): sp = text(b['note'], 36, 5); put(im, sp, W / 2, 1140 if not on else 1118, min(1, 1020 / sp.width))
        if 'count' in B and t >= B['count'][0]: q = (t - B['count'][0]) / .8; n = B['count'][1] - int(q); n > 0 and (put(im, text(b.get('count_text', 'あなたなら{y|どっち？}'), 84, 12), 505, 1200), put(im, rrect(300, 300, 150, '#e60012', '#ffffff', 10), W / 2, 1430, .82 + .18 * (1 - q % 1)), put(im, text(str(n), 210, 0, shadow=False), W / 2, 1430, .82 + .18 * (1 - q % 1)))
        if t >= s.E: e = s.j['end']; endcard(im, t - s.E, e['q'], e['sub'], str(s.dir / 'thumb.jpg'))
        return im

    # ---- 音 ----
    def audio(s, out):
        n = int(s.dur * SR); o = np.zeros((n, 2), np.float32); t = np.arange(n) / SR
        if s.pieces:
            v = pcm(str(s.dir / 'voice.m4a')); w = np.zeros((n, 2), np.float32)
            for a, z, at in s.pieces: x = tempo(v[int(a * SR):int(z * SR)], s.tempo); k = int(.012 * SR); x[:k] *= np.linspace(0, 1, k)[:, None]; x[-k:] *= np.linspace(1, 0, k)[:, None]; i = int(at * SR); x = x[:n - i]; w[i:i + len(x)] += x
            o += w * 10 ** ((-17 - rmsdb(w)) / 20)
        g = s.j['bgm']; b = pcm(str(NEKO / 'assets/memes/raw/bgm' / (g['file'] + '.m4a')))[int(g.get('ss', 0) * SR):]; b = np.concatenate([b] * (n // len(b) + 1))[:n].copy(); b *= 10 ** ((0 - rmsdb(b)) / 20); db = g.get('db', -19 if s.silent else -33); end = g.get('end_db', -19 if s.silent else -22)
        lv = db + (end - db) * np.clip((t - s.E) / .5, 0, 1)
        for B in s.B:   # 考える時間は声が無いので、曲を少し上げる
            if 'count' in B: a = B['count'][0]; lv = np.maximum(lv, db + (-23 - db) * np.clip((t - a) / .25, 0, 1) * np.clip((B['t1'] - t) / .25, 0, 1))
        o += b * (10 ** (lv / 20) * np.clip(t / .15, 0, 1) * np.clip((s.dur - t) / .8, 0, 1))[:, None].astype(np.float32)
        fx = [(s.E, 'whoosh', .5), (s.E + 1.1, 'ok', .9)]
        for B in s.B:
            b = B['b']
            if B['i']: fx.append((B['t0'], b.get('sfx', 'whoosh'), .4))
            for m in b.get('marks', []): fx.append((s.T(B, m.get('at')), m.get('sfx', 'pop'), .6))
            for z in (b['big'] if isinstance(b.get('big'), list) else [b['big']] if b.get('big') else []): fx.append((s.T(B, z.get('at')) + (.8 if 'to' in z else 0), z.get('sfx', 'coin' if 'to' in z else 'pop'), .8))
            sh = b.get('show', {})
            if 'card' in sh: fx += [(s.T(B, a), 'pop', .6) for a, _ in sh['card']['rows']]
            if 'choice' in sh: c = sh['choice']; fx += [(s.T(B, a, i * .18), 'pop', .6) for i, a in enumerate(c.get('at', [None] * len(c['items'])))] + ([(s.T(B, c.get('win_at')), 'ok', .9)] if c.get('win') else [])
            if 'count' in B: fx += [(B['count'][0] + i * .8, 'pop', .7) for i in range(B['count'][1])]
        k = s.j['hook']; B = s.B[0]; k.get('big') and fx.append((s.T(B, k['big'].get('at')) + (.8 if 'to' in k['big'] else 0), 'coin', .9)); k.get('pill') and fx.append((s.T(B, k.get('pill_at', 1.2)), 'pop', .8)); k.get('extra') and fx.append((s.T(B, k.get('extra_at', 2.0)), 'boom', .5))
        for a, name, vol in fx: x = sfx(name) * vol; i = int(max(0, a) * SR); x = x[:n - i]; o[i:i + len(x)] += x[:, None]
        o = np.tanh(o * .9) / .9; w = wave.open(str(out), 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(o, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()


_R = {}


# ---- 決まりの確認 ----
def texts(j):
    """画面に出る文字を全部集める [(場所, 文字)]"""
    o = [('題名の帯', x) for x in j['header']] + [('冒頭', x) for x in j['hook']['lines']] + [('冒頭', j['hook'].get(k)) for k in ('pill', 'extra')] + [('最後', j['end']['q']), ('最後', j['end']['sub'])]
    g = j['hook'].get('big'); g and o.append(('冒頭', g.get('text') or g['fmt'].replace('%s', f"{g['to']:,.{g.get('dec', 0)}f}")))
    for i, b in enumerate(j['beats']):
        w = f'場面{i + 1}'; o += [(w + 'の字幕', x[1]) for x in b.get('say', [])] + [(w, m['text']) for m in b.get('marks', []) if 'text' in m] + [(w, b.get('note'))]; o.append((w, b['tag']['text'] if isinstance(b.get('tag'), dict) else b.get('tag')))
        for g in (b['big'] if isinstance(b.get('big'), list) else [b['big']] if b.get('big') else []): o.append((w, g.get('text') or g['fmt'].replace('%s', f"{g['to']:,.{g.get('dec', 0)}f}")))
        sh = b.get('show', {})
        for k in ('card', 'choice', 'bars'):
            if k in sh: c = sh[k]; o.append((w, c.get('title'))); o += [(w, str(x[-1])) for x in c.get('rows', c.get('items', []))] + ([(w, x[0]) for x in c['items']] if k == 'bars' else [])
    return [(a, x) for a, x in o if x]


BAN = [(r'\d{1,2}\s*[:：]\s*\d{2}', '本編の時刻のような表記（時刻は出さない。最初から全部見てほしいため）'), (r'第\s*[0-9０-９一二三四五六七八九十]+\s*弾', '「第○弾」'), (r'必ず(儲|もう|勝て)|絶対に?(儲|勝て)|元本保証', '断定的な儲け話'), (r'LINE|ライン登録|口座開設|無料WEB|アフィリ', 'LINE・口座・教材への誘導'), (r'前回|続編|シリーズ', '前作を見ていないと分からない言葉')]


def check(c):
    j = c.j; bad, warn = [], []; T = texts(j); kind = j.get('kind', '')
    for w, x in T:
        for r, m in BAN: re.search(r, plain(x)) and bad.append(f'{w}「{plain(x)}」: {m}')
        if len(re.findall(r'\{\w\|', x)) != x.count('}'): bad.append(f'{w}「{x}」: 色の書き方は {{y|文字}}')
    if not 40 <= c.dur <= 61: bad.append(f'長さ {c.dur:.1f}秒（40〜60秒にする）')
    if not c.silent:
        spoken = nums(' '.join(p['text'] for p in c.bank['phrases'])) | nums(' '.join(c.bank.get('slide_text', {}).values())); fact = nums(' '.join(f['text'] for f in j.get('facts', [])))
    else: spoken = nums(' '.join(c.bank.get('slide_text', {}).values())); fact = nums(' '.join(f['text'] for f in j.get('facts', [])))
    for w, x in T + [('題名', j['upload']['title']), ('概要欄', j['upload']['hook']), ('概要欄', j['upload'].get('note', ''))]:
        n = {z for z in nums(plain(x)) if len(z) > 1 or '.' in z} - spoken - fact; n and bad.append(f'{w}「{plain(x)}」: 数字 {sorted(n)} が本編に無い。公式の資料などで確かめて facts に {{"text": …, "src": URL}} を書くか、消す')
    for f in j.get('facts', []): str(f.get('src', '')).startswith('http') or bad.append(f"facts「{f.get('text')}」: 出典のURLが無い")
    for B in c.B:
        i = B['i'] + 1; d = B['say1'] - B['t0']; sh = B['b'].get('show', {})
        for a, z, x in B['caps']:
            if not x: continue
            if x.count('\n') > 1: bad.append(f'場面{i}の字幕「{plain(x)}」: 2行まで')
            k = 910 / text(x, 84, 12).width; k < .74 and bad.append(f'場面{i}の字幕「{plain(x)}」: 1行が長すぎて小さくなる（1行11文字くらいまで。2行に分ける）'); z - a > 6 and warn.append(f'場面{i}: 同じ字幕が{z - a:.1f}秒続く「{plain(x)}」')
        d > 9.5 and bad.append(f'場面{i}: 同じ画面が{d:.1f}秒続く（9秒くらいまで。場面を分けるか、寄る・印を付ける）')
        moving = sh.get('to') or B['b'].get('marks') or B['b'].get('big') or set(sh) & {'card', 'choice', 'bars', 'chart', 'py'} or ('img' not in sh and len(c.seq(B, sh)) > 1)
        if d > 5 and not moving: warn.append(f'場面{i}: {d:.1f}秒のあいだ画面に変化がない（印・大きな文字・寄りを足す）')
        c.band(B, bad)
        if B['i'] and not any(x[2] for x in B['caps']): bad.append(f'場面{i}: 字幕が無い（音を消して見る人にも伝わるように）')
    if len(c.B) < 6: bad.append(f'場面が{len(c.B)}個しかない（7〜12個）')
    hn = j.get('hide_n'); used = {m for B in c.B for m in B['used']}
    if not j.get('hide'): bad.append('hide（横動画に残す所と、その理由）が無い')
    if '操作' not in kind and not c.silent:
        if not hn: bad.append('hide_n（横動画に残す句の番号の範囲 [最初, 最後]）が無い')
        else: x = sorted(m for m in used if hn[0] <= m <= hn[1]); x and bad.append(f'横動画に残すはずの句を使っている: {x}')
    for f in sorted((CLIPS / 'scripts').glob('*.json')):
        o = json.loads(f.read_text(encoding='utf-8'))
        if o['id'] == c.id: continue
        if o['src'] == j['src'] and not c.silent:
            u = {m for b in o['beats'] for x in b.get('say', []) for m in (range(x[0][0], x[0][1] + 1) if isinstance(x[0], list) else [x[0]])}; r = len(u & used) / max(1, len(used)); r > .3 and bad.append(f"{o['id']} と同じ所を{r:.0%}使っている（30%まで）")
        if o['upload']['title'] == j['upload']['title']: bad.append(f"題名が {o['id']} と同じ")
    pc = NEKO / 'publish' / 'published-clips.json'
    if pc.exists():   # 直前の切り抜きと同じBGMにしない
        L = sorted((r['publishAt'], r.get('bgm'), k) for k, r in json.loads(pc.read_text(encoding='utf-8')).items() if k != c.id and not r.get('deletedAt')); L and L[-1][1] == j['bgm']['file'] and bad.append(f"BGM が直前の切り抜き {L[-1][2]} と同じ")
    u = j['upload']; tl = len(u['title']); tl > 60 and bad.append(f'題名が{tl}文字（60文字まで）'); re.search('[<>]', u['title']) and bad.append('題名に < > は使えない')
    3 <= len(u['hashtags']) <= 8 or bad.append('hashtags は3〜8個'); all(h.startswith('#') for h in u['hashtags']) or bad.append('hashtags は # から始める'); u.get('note') or bad.append('upload.note（概要欄のひとこと解説）が無い')
    for z in used:   # 文の途中で切れていないか
        p = c.P[z]
        if not p['text'].endswith(('。', '？', '！')) and z + 1 not in used: warn.append(f"句{z}「{p['text']}」で文が途切れる（次の句{z + 1}も使うか、続きが自然か確かめる）")
    return bad, warn


# ---- 書き出し ----
def _part(a):
    path, i0, i1, out = a; c = Clip(path)
    p = subprocess.Popen([FF, '-nostdin', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-threads', '2', out], stdin=subprocess.PIPE)
    for i in range(i0, i1): p.stdin.write(c.frame(i / FPS).convert('RGB').tobytes())
    p.stdin.close(); p.wait(); return out


def grid(c, times, out, cols=8, w=236):
    h = w * 16 // 9; im = Image.new('RGB', (cols * w, h * math.ceil(len(times) / cols))); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT_LABEL, 17)
    for i, t in enumerate(times): x, y = i % cols * w, i // cols * h; im.paste(c.frame(t).convert('RGB').resize((w - 3, h - 3), Image.LANCZOS), (x, y)); d.rectangle((x, y, x + 52, y + 22), fill='black'); d.text((x + 4, y), f'{t:.1f}', fill='yellow', font=f)
    im.save(out, quality=88); print('一覧:', out)


def times(c):
    """場面ごとに、字幕が変わるたびの1コマ（変わった直後は動きの途中なので少し後ろ）"""
    o = [.05, 1.0]
    for B in c.B:
        for a, z, x in B['caps']: o.append(round(a + max(.3, (z - a) * .75), 2))
    return sorted(set(o)) + [c.E + .9, c.E + 3]


def build(path):
    from multiprocessing import Pool
    c = Clip(path); n = int(c.dur * FPS); OUT.mkdir(exist_ok=True); tmp = OUT / '_tmp'; tmp.mkdir(exist_ok=True); wv = tmp / f'{c.id}.wav'; c.audio(wv); w = min(8, max(2, os.cpu_count() or 2)); st = [n * k // w for k in range(w + 1)]
    with Pool(w) as p: parts = p.map(_part, [(str(path), st[k], st[k + 1], str(tmp / f'{c.id}_{k}.mp4')) for k in range(w)])
    (tmp / f'{c.id}.txt').write_text('\n'.join(f"file '{pathlib.Path(x).as_posix()}'" for x in parts))
    ln = 'loudnorm=I=-14:TP=-1.5:LRA=11'; r = subprocess.run([FF, '-nostdin', '-hide_banner', '-i', str(wv), '-af', ln + ':print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr; q = json.loads(r[r.rindex('{'):r.rindex('}') + 1])
    ln += f":measured_I={q['input_i']}:measured_TP={q['input_tp']}:measured_LRA={q['input_lra']}:measured_thresh={q['input_thresh']}:offset={q['target_offset']}:linear=true"; mp4 = OUT / f'{c.id}.mp4'
    subprocess.run([FF, '-nostdin', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(tmp / f'{c.id}.txt'), '-i', str(wv), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', ln + ',aresample=48000', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(mp4)], check=True)
    B = c.B[0]; c.frame(c.j.get('thumb', B['t1'] - .3)).convert('RGB').save(OUT / f'{c.id}_thumbnail.png'); grid(c, times(c), OUT / f'{c.id}_sheet.jpg'); probe(c, mp4)


def probe(c, mp4):
    i = json.loads(subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate:format=duration', '-of', 'json', str(mp4)], capture_output=True, text=True).stdout); v = next(s for s in i['streams'] if s['codec_type'] == 'video'); d = float(i['format']['duration']); bad = []
    l = subprocess.run([FF, '-nostdin', '-hide_banner', '-i', str(mp4), '-af', 'loudnorm=print_format=json', '-vn', '-f', 'null', '-'], capture_output=True, text=True).stderr; q = json.loads(l[l.rindex('{'):l.rindex('}') + 1]); I, TP = float(q['input_i']), float(q['input_tp'])
    a = np.frombuffer(subprocess.run([FF, '-nostdin', '-v', 'error', '-i', str(mp4), '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout, np.int16) / 32768; e = 20 * np.log10(np.sqrt((a[:len(a) // 800 * 800].reshape(-1, 800) ** 2).mean(1)) + 1e-6); q0 = e[:-8] < -52; z = [round(k * .05, 1) for k in range(len(q0) - 8) if q0[k:k + 8].all()]
    if (v['width'], v['height']) != (W, H): bad.append('大きさが違う')
    if abs(d - c.dur) > .3: bad.append(f'長さがずれている {d:.2f} / {c.dur:.2f}')
    if not -15.5 <= I <= -12.8: bad.append(f'音量 {I} LUFS')
    if TP > -.8: bad.append(f'音の最大 {TP} dBTP')
    if z: bad.append(f'0.4秒以上、音がほとんど無い所 {z[:10]}秒')
    print(f"{mp4.name}: {v['width']}x{v['height']} {d:.1f}秒 {I} LUFS {TP} dBTP", '／'.join(bad) or '音・大きさは問題なし')
    if bad: sys.exit(1)


if __name__ == '__main__':
    path = pathlib.Path(sys.argv[1]).resolve(); c = Clip(path); bad, warn = check(c); print(f"{c.id}: {c.dur:.1f}秒・場面{len(c.B)}個")
    for x in warn: print('  注意:', x)
    for x in bad: print('  止める:', x)
    if '--check' in sys.argv: sys.exit(1 if bad else 0)
    if '--snap' in sys.argv: k = sys.argv.index('--snap') + 1; OUT.mkdir(exist_ok=True); grid(c, [float(x) for x in sys.argv[k].split(',')] if k < len(sys.argv) else times(c), OUT / f'{c.id}_snap.jpg'); sys.exit(1 if bad else 0)
    if bad: raise SystemExit('「止める」を直してから書き出す')
    build(path)
