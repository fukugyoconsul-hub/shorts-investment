# 動物ミームのショートを台本（stories/<id>.json）から作る。ナレーションなし：ミームの映像と音＋見出し・段階タグ・残高メーター・吹き出し＋BGM
# 使い方: python -X utf8 build/make_short.py stories/001_kyuryobi.json [--snap]
#   → renders/<id>.mp4（1080x1920・30fps）、--snap で build/<id>/snap.jpg（確認用のコマ一覧）
# 仕組み: 場面（beat）ごとに ffmpeg で1本ずつ作り（背景の写真 → 緑を抜いたミーム → 文字の画像）、つないでから BGM を足す
#   ミームの緑の色と、動物の写っている範囲は素材ごとに自動で測る（緑の濃さが素材ごとに違うため）
#   音: ミームの音は1つずつ -16 LUFS にそろえる。BGM は台本の bgm.beats の場面だけ一定の音量で鳴らす（曲入りのミームと重ねない）。最後に全体を -14 LUFS
import json, sys, subprocess, shutil, pathlib, re, math, statistics as st
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from env import FF, FFPROBE, FONT_BOLD, FONT_LABEL
W, H, FPS = 1080, 1920, 30
HEADER = 300
FONT = FONT_BOLD   # クラウド: Noto Sans CJK JP Black／手元: HG創英角ゴシックUB（build/env.py）
def font(size): return ImageFont.truetype(FONT, size)

story_path = pathlib.Path(sys.argv[1]); story = json.load(open(story_path, encoding="utf-8"))
SID = story["id"]; WORK = ROOT / "build" / SID; WORK.mkdir(parents=True, exist_ok=True); (ROOT / "renders").mkdir(exist_ok=True)
MAXB = story.get("max_balance", 1)
METER = story.get("meter_label", "残高"); UNIT = story.get("unit", "円")
import unicodedata
_CAT = json.load(open(ROOT / "assets/memes/catalog.json", encoding="utf-8"))
_CAT = _CAT["items"] if isinstance(_CAT, dict) else _CAT
_NORM = {unicodedata.normalize("NFKC", p.relative_to(ROOT / "assets/memes/raw").as_posix()).replace(" ", "").lower(): p.relative_to(ROOT / "assets/memes/raw").as_posix()
         for p in (ROOT / "assets/memes/raw").glob("*/*") if p.suffix.lower() in (".mp4", ".mov", ".webm")}
def resolve(a):
    """actor の file を実在のファイル名にそろえる（id 指定・全角半角や空白の違いを吸収）"""
    if a.get("id") and not a.get("file"):
        it = next((c for c in _CAT if c["id"] == a["id"]), None)
        if not it: raise SystemExit(f"素材 id が見つかりません: {a['id']}")
        a["file"] = it["file"].removeprefix("raw/")
        for k, v in (it.get("place") or {}).items(): a.setdefault(k, v)  # 素材ごとの置き方（切り口の向きなど。catalog の place）
    f = a["file"].removeprefix("raw/")
    if not (ROOT / "assets/memes/raw" / f).exists():
        k = unicodedata.normalize("NFKC", f).replace(" ", "").lower()
        if k not in _NORM: raise SystemExit(f"素材ファイルが見つかりません: {f}")
        f = _NORM[k]
    a["file"] = f
for _b in story["beats"]:
    for _a in _b["actors"]: resolve(_a)
if story.get("thumb", {}).get("actor"): resolve(story["thumb"]["actor"])

def run(args, **kw):
    r = subprocess.run([FF, "-hide_banner", "-v", "error", "-y"] + args, capture_output=True, text=True, encoding="utf-8", errors="ignore", **kw)
    if r.returncode: raise SystemExit("ffmpeg 失敗:\n" + r.stderr[-3000:])
    return r

def loudness(args):
    """integrated loudness (LUFS) of the given input args"""
    r = subprocess.run([FF, "-hide_banner", "-nostats"] + args + ["-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else None

# ---------- ミームの緑と写っている範囲を測る ----------
import time; RUN_STAMP = time.strftime("%Y%m%d_%H%M%S")
PROBE_N = 0  # 確認用のコマは毎回別の名前で書く（同じ名前だと、書けなかったときに前のコマを読んでしまう）
def analyze(file, ss, dur):
    src = str(ROOT / "assets/memes/raw" / file)
    clip = float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True).stdout.strip() or 0)
    span = max(min(ss + dur, clip - 0.1) - ss - 0.05, 0.1)  # 素材の長さを超えて測らない（超えると前のコマを読んでしまう）
    global PROBE_N
    frames = []
    for k in range(12):  # 12コマの和集合（動き回る素材の手足が切れないように）
        PROBE_N += 1; o = WORK / "_probe" / RUN_STAMP / f"{PROBE_N:04d}.png"; o.parent.mkdir(parents=True, exist_ok=True)
        run(["-ss", f"{ss + 0.05 + k * span / 12:.2f}", "-i", src, "-frames:v", "1", str(o)])
        if o.exists(): frames.append(np.asarray(Image.open(o).convert("RGB")).astype(int))
    h, w, _ = frames[0].shape
    ring = np.concatenate([np.concatenate([f[:6].reshape(-1, 3), f[-6:].reshape(-1, 3), f[:, :6].reshape(-1, 3), f[:, -6:].reshape(-1, 3)]) for f in frames])
    greenish = ring[(ring[:, 1] > ring[:, 0] + 50) & (ring[:, 1] > ring[:, 2] + 30)]
    key = np.median(greenish if len(greenish) > 100 else ring, axis=0).astype(int)
    fg = np.zeros((h, w), bool)
    for f in frames:
        d = np.abs(f - key).sum(axis=2)
        gr = (f[:, :, 1] > f[:, :, 0] + 40) & (f[:, :, 1] > f[:, :, 2] + 25)
        dark = f.sum(axis=2) < 40  # 素材の頭の黒いコマ
        fg |= (d > 120) & ~gr & ~dark
    rows = np.where(fg.sum(axis=1) > w * 0.01)[0]; cols = np.where(fg.sum(axis=0) > h * 0.01)[0]
    if len(rows) == 0: rows, cols = np.arange(h), np.arange(w)
    m = 24
    x0, x1 = max(cols[0] - m, 0), min(cols[-1] + m, w - 1); y0, y1 = max(rows[0] - m, 0), min(rows[-1] + m, h - 1)
    return {"key": "0x%02X%02X%02X" % tuple(key), "box": [int(x0), int(y0), int(x1 - x0 + 1) // 2 * 2, int(y1 - y0 + 1) // 2 * 2], "src_wh": [w, h], "touch_bottom": bool(y1 >= h - 12), "clip": clip}

# ---------- 画像（見出し・背景・文字） ----------
def rounded(d, box, r, fill, outline=None, width=0): d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)

def text_w(f, s): return f.getbbox(s)[2] - f.getbbox(s)[0]

def base_image(beat):
    img = Image.new("RGB", (W, H), "black")
    bg = Image.open(ROOT / "assets/bg" / (beat["bg"] + ".png")).convert("RGB")
    sc = max(W / bg.width, (H - HEADER) / bg.height); bg = bg.resize((round(bg.width * sc), round(bg.height * sc)), Image.LANCZOS)
    x = (bg.width - W) // 2; bg = bg.crop((x, 0, x + W, H - HEADER))
    if beat.get("tint"):
        r, g, b, a = beat["tint"]; bg = Image.blend(bg, Image.new("RGB", bg.size, (r, g, b)), a)
    img.paste(bg, (0, HEADER))
    d = ImageDraw.Draw(img)
    for i, (line, col) in enumerate(zip(story["title"], ["white", "#ffe100"])):
        size = 82
        while text_w(font(size), line) > W - 50: size -= 2
        f = font(size); tw = text_w(f, line)
        d.text(((W - tw) // 2, 52 + i * 112), line, font=f, fill=col, stroke_width=4, stroke_fill="#b00000" if i else "black")
    return img

def meter_color(r): return "#18a34a" if r > 0.5 else ("#f08c00" if r > 0.15 else "#e01e1e")

BUBBLES = {}  # 段階ごとの吹き出しの枠（behind_bubble の置き方で使う）

def ui_image(beat, ph, placed):
    """文字の画像と、文字のいちばん下の y を返す"""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img); bottom = 640
    # 段階タグ
    if beat.get("tag"):
        f = font(64); tw = text_w(f, beat["tag"])
        rounded(d, (36, 326, 36 + tw + 56, 426), 18, "#e01e1e", "white", 5)
        d.text((64, 340), beat["tag"], font=f, fill="white")
    # 残高と色のメーター（数字の話だけ）
    y = 446
    if ph.get("balance") is not None:
        bal = ph["balance"]; ratio = max(min(bal / MAXB, 1), 0)
        rounded(d, (36, 446, W - 36, 640), 26, "white", "black", 6)
        d.text((70, 500), METER, font=font(56), fill="black")
        s = f"{bal:,}{UNIT}"; fn = font(110)
        while text_w(fn, s) > W - 140 - text_w(font(56), METER) - 40: fn = font(fn.size - 4)
        d.text((W - 70 - text_w(fn, s), 462 + (110 - fn.size) // 2), s, font=fn, fill=meter_color(ratio), stroke_width=2, stroke_fill="black")
        rounded(d, (70, 594, W - 70, 624), 15, "#dddddd")
        if ratio > 0: rounded(d, (70, 594, 70 + max(int((W - 140) * ratio), 30), 624), 15, meter_color(ratio))
        y = 660
    # 増えた・減ったお金
    if ph.get("delta"):
        fl = font(58); lines = [(n, v) for n, v in ph["delta"]]
        bh = 22 + 74 * len(lines)
        rounded(d, (36, y, W - 36, y + bh), 20, (0, 0, 0, 170))
        for k, (n, v) in enumerate(lines):
            amt = ("+" if v > 0 else "−") + f"{abs(v):,}{UNIT}"
            d.text((66, y + 14 + 74 * k), n, font=fl, fill="white")
            d.text((W - 66 - text_w(fl, amt), y + 14 + 74 * k), amt, font=fl, fill="#3dff7a" if v > 0 else "#ff3b3b", stroke_width=3, stroke_fill="black")
        y += bh + 22; bottom = y
    # 吹き出し（白地に緑の枠）
    if ph.get("say"):
        fs = font(72); lines = ph["say"].split("\n")
        while max(text_w(fs, l) for l in lines) > W - 160: fs = font(fs.size - 3)
        bw = max(text_w(fs, l) for l in lines) + 100; bh = 44 + int(fs.size * 1.22) * len(lines)
        x0 = (W - bw) // 2; y0 = max(y, (800 if ph.get("balance") is not None else 560) if not ph.get("delta") else y)
        rounded(d, (x0, y0, x0 + bw, y0 + bh), 38, "white", "#21b04b", 12); BUBBLES[id(ph)] = (x0, y0, x0 + bw, y0 + bh)
        for k, l in enumerate(lines):
            d.text(((W - text_w(fs, l)) // 2, y0 + 24 + int(fs.size * 1.22) * k), l, font=fs, fill="black")
        if ph.get("sayer"):
            fsy = font(46); t = ph["sayer"]; tw = text_w(fsy, t)
            rounded(d, (x0 - 6, y0 - 44, x0 + tw + 34, y0 + 14), 12, "#e01e1e", "white", 4); d.text((x0 + 14, y0 - 38), t, font=fsy, fill="white")
        bottom = y0 + bh
    # 名前のラベル（出ているミームだけ）
    for a, p in placed:
        if not a.get("label") or a.get("at", 0) > ph["t"] + 1e-6: continue
        fl = font(54); t = a["label"]; tw = text_w(fl, t)
        col = "#e01e1e" if a.get("label_color") == "red" else "#1f5fd6"
        lx = min(max(p["x"] + p["w"] * 0.80 - tw / 2, 20), W - tw - 70); ly = max(p["y"] + 8, bottom + 12)
        rounded(d, (lx, ly, lx + tw + 44, ly + 78), 14, col, "white", 5); d.text((lx + 22, ly + 10), t, font=fl, fill="white")
    return img, bottom

def stamp_image(text):
    fs = font(112); tw = text_w(fs, text)
    im = Image.new("RGBA", (tw + 120, 230), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    rounded(d, (10, 10, tw + 110, 220), 30, "#e01e1e", "white", 12)
    d.text((60, 46), text, font=fs, fill="white", stroke_width=4, stroke_fill="#600000")
    return im.rotate(-7, expand=True, resample=Image.BICUBIC)

# ---------- 場面を1本ずつ作る ----------
segs = []; t_acc = 0.0; windows = []
for bi, beat in enumerate(story["beats"], 1):
    dur = beat["dur"]; windows.append((t_acc, t_acc + dur)); t_acc += dur
    out = WORK / f"beat{bi:02d}.mp4"; segs.append(out)
    placed = []
    for a in beat["actors"]:
        at = a.get("at", 0.0); need = dur - at
        info = analyze(a["file"], a.get("ss", 0), need)
        bx, by, bw, bh = info["box"]
        maxw = a.get("maxw", 1040)
        if a.get("behind_bubble"):  # 吹き出しの後ろからのぞく置き方: 素材の上の切り口を吹き出しの下の辺に隠す（頭が上で切れている素材用）
            for ph in beat["phases"]: ui_image(beat, ph, [])
            boxes = [BUBBLES.get(id(ph)) for ph in beat["phases"] if ph["t"] < dur]
            if any(b is None for b in boxes): raise SystemExit(f"behind_bubble の素材（{a.get('id')}）を置く場面は、どの段階にも吹き出し（say）が要ります（切り口が見えるため）")
            inner = max(b[0] for b in boxes) + 46, min(b[2] for b in boxes) - 46
            maxw = min(maxw, inner[1] - inner[0])
        sc = min(a.get("h", 1000) / bh, maxw / bw)
        w, h = int(bw * sc) // 2 * 2, int(bh * sc) // 2 * 2
        cx = a.get("cx", W // 2); bottom = a.get("bottom", H if info["touch_bottom"] else H - 60)
        y = bottom - h
        top_limit = max(ui_image(beat, ph, [])[1] for ph in beat["phases"] if ph["t"] < dur) + 14
        if y < top_limit and not a.get("overlap_ok") and not a.get("behind_bubble"):
            cut = 0.18 if info["touch_bottom"] else 0.10  # 下にはみ出してよい割合（ショートの下は文字が重なる所）
            if (top_limit + h) - H <= cut * h: y = top_limit
            else:
                h2 = int((H - top_limit) / (1 - cut)) // 2 * 2; w = int(w * h2 / h) // 2 * 2; sc = sc * h2 / h; h = h2; y = top_limit
        if a.get("behind_bubble"):
            y = min(b[3] for b in boxes) - a.get("behind_px", 44); cx = a.get("cx", (inner[0] + inner[1]) // 2)
        x = cx - w / 2
        if a.get("align") == "right": x = W - w + 24 * sc   # 素材の切り口（まっすぐな辺）を画面の端にそろえて隠す
        if a.get("align") == "left": x = -24 * sc
        loop = need > info["clip"] - a.get("ss", 0) - 0.05
        if loop: print(f"  注意: {pathlib.Path(a['file']).stem[:24]} は {info['clip']:.1f}秒しかないので、くり返して使います")
        placed.append((a, {"x": int(x), "y": int(y), "w": w, "h": h, **info, "sc": sc, "loop": loop}))
    base = WORK / f"beat{bi:02d}_base.png"; base_image(beat).save(base)
    phases = beat["phases"]; uis = []
    for k, ph in enumerate(phases):
        p = WORK / f"beat{bi:02d}_ui{k}.png"; ui_image(beat, ph, placed)[0].save(p)
        uis.append((p, ph["t"], phases[k + 1]["t"] if k + 1 < len(phases) else dur + 1))
    args = ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur}", "-i", str(base)]
    for a, p in placed:
        args += (["-stream_loop", "-1"] if p["loop"] else []) + ["-ss", f"{a.get('ss', 0)}", "-t", f"{dur - a.get('at', 0):.3f}", "-i", str(ROOT / "assets/memes/raw" / a["file"])]
    for p, _, _ in uis: args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur}", "-i", str(p)]
    if beat.get("stamp"):
        sp = WORK / f"beat{bi:02d}_stamp.png"; stamp_image(beat["stamp"]["text"]).save(sp)
        args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur}", "-i", str(sp)]
    fc = []; cur = "[0:v]"; n_act = len(placed)
    for i, (a, p) in enumerate(placed, 1):
        at = a.get("at", 0.0); bx, by, bw, bh = p["box"]
        fc.append(f"[{i}:v]fps={FPS},crop={bw}:{bh}:{bx}:{by},chromakey=color={p['key']}:similarity={a.get('sim', 0.16)}:blend=0.08,{'despill=type=green:mix=%s:expand=0,' % a.get('despill', 0.35) if a.get('despill', 0.35) else ''}"
                  f"scale={p['w']}:{p['h']}:flags=lanczos,format=yuva420p,split[k{i}][q{i}]")
        er = a.get("erode", 1)  # 透明のふちを削る回数（緑のふち残りを消す）
        fc.append(f"[q{i}]alphaextract" + ",erosion" * er + f"[m{i}]")
        fc.append(f"[k{i}][m{i}]alphamerge,tpad=stop_mode=clone:stop_duration={dur},trim=0:{dur - at:.3f},setpts=PTS-STARTPTS+{at}/TB[a{i}]")
        y_expr = f"{p['y']}" if a.get("behind_bubble") else f"{p['y']}+max(0\\,({at}+0.2-t)/0.2)*420"  # behind_bubble は下から出すと切り口が見えるので、その場に出す
        fc.append(f"{cur}[a{i}]overlay=x={p['x']}:y='{y_expr}':eval=frame:eof_action=pass[v{i}]"); cur = f"[v{i}]"
    for k, (p, t0, t1) in enumerate(uis):
        idx = 1 + n_act + k
        fc.append(f"{cur}[{idx}:v]overlay=0:0:enable='between(t,{t0},{t1 - 0.001:.3f})'[u{k}]"); cur = f"[u{k}]"
    if beat.get("stamp"):
        idx = 1 + n_act + len(uis); st0 = beat["stamp"]["t"]
        fc.append(f"{cur}[{idx}:v]overlay=x='(W-w)/2+if(lt(t-{st0},0.45),sin((t-{st0})*70)*22,0)':y={beat['stamp'].get('y', 700)}:eval=frame:enable='gte(t,{st0})'[s]"); cur = "[s]"
    fc.append(f"{cur}format=yuv420p[vout]")
    # 音
    amix = []
    for i, (a, p) in enumerate(placed, 1):
        seg_args = ["-ss", f"{a.get('ss', 0)}", "-t", f"{dur - a.get('at', 0):.3f}", "-i", str(ROOT / "assets/memes/raw" / a["file"])]
        L = loudness(seg_args); g = (a.get("lufs", -16) - L) if L is not None and L > -60 else 0
        ms = int(a.get("at", 0) * 1000)
        fc.append(f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={g:.2f}dB,adelay={ms}|{ms},apad,atrim=0:{dur}[aa{i}]"); amix.append(f"[aa{i}]")
    if amix:
        fc.append("".join(amix) + f"amix=inputs={len(amix)}:normalize=0:duration=longest,atrim=0:{dur}[aout]")
    else:
        fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{dur}[aout]")
    run(args + ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{dur}", str(out)])
    print(f"場面{bi} {dur}秒 ok", [(pathlib.Path(a['file']).stem[:20], p["key"], p["box"]) for a, p in placed])

# ---------- つなぐ → BGM → 音量 ----------
def density(seg):
    """場面の音のうち、鳴っている時間の割合（0.1秒ごとに -35dBFS を超えるか）"""
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", str(seg), "-af", "asetnsamples=4800,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    v = [float(x) for x in re.findall(r"RMS_level=(-?[\d.]+|-inf)", r.stderr.replace("-inf", "-200"))]
    return sum(1 for x in v if x > -35) / len(v) if v else 0
lst = WORK / "concat.txt"; lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
cat = WORK / "concat.mp4"; run(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(cat)])
total = t_acc; final = ROOT / "renders" / f"{SID}.mp4"
bg = story.get("bgm")
if bg and bg.get("beats") == "auto":
    dens = [density(sg) for sg in segs]
    bg["beats"] = [i for i, dn in enumerate(dens, 1) if dn < 0.6 and not story["beats"][i - 1].get("no_bgm")]
    print("BGM を流す場面:", bg["beats"], "（音の割合", [round(x, 2) for x in dens], "）")
if bg and bg.get("beats"):
    bfile = str(ROOT / bg["file"]); Lb = loudness(["-i", bfile]); gb = bg.get("lufs", -27) - Lb
    env = "+".join(f"clip((t-{windows[i-1][0]:.3f})/0.15\\,0\\,1)*clip(({windows[i-1][1]:.3f}-t)/0.15\\,0\\,1)" for i in bg["beats"])
    fc = (f"[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=0:{total},volume={gb:.2f}dB,volume='{env}':eval=frame[b];"
          f"[0:a][b]amix=inputs=2:normalize=0:duration=first[m]")
    mixed = WORK / "mixed.mp4"
    run(["-i", str(cat), "-stream_loop", "-1", "-i", bfile, "-filter_complex", fc, "-map", "0:v", "-map", "[m]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total}", str(mixed)])
else:
    mixed = cat
Lm = loudness(["-i", str(mixed)]); gm = max(min(-14 - Lm, 8), -8)
run(["-i", str(mixed), "-af", f"volume={gm:.2f}dB,alimiter=limit=0.75:level=false", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)])  # faststart＝再生ソフトがすぐ音と映像を読めるように。limit=0.75（約-2.5dB）は AAC にしたあとの山（真のピーク）が0dBを超えないため（2026-12-17、0.89だと+0.3dBTPの動画が出た）
print("完成:", final, f"{total:.1f}秒", "音量", round(loudness(["-i", str(final)]) or 0, 1), "LUFS")

if "--snap" in sys.argv:
    times = []
    for (a, b) in windows: times += [a + 0.25, a + min(1.3, (b - a) / 2), b - 0.3]
    thumbs = []
    for k, t in enumerate(times):
        o = WORK / f"_snap_{k:02d}.jpg"; run(["-ss", f"{t:.2f}", "-i", str(final), "-frames:v", "1", "-vf", "scale=270:480", str(o)]); thumbs.append((t, Image.open(o).convert("RGB")))
    cols = 10; rows = math.ceil(len(thumbs) / cols)
    sh = Image.new("RGB", (cols * 274, rows * 500), "white"); d = ImageDraw.Draw(sh); fz = ImageFont.truetype(FONT_LABEL, 16)
    for k, (t, im) in enumerate(thumbs):
        X, Y = (k % cols) * 274, (k // cols) * 500; sh.paste(im, (X, Y + 18)); d.text((X + 2, Y), f"{t:.1f}s", fill="red", font=fz)
    sh.save(WORK / "snap.jpg", quality=85); print("確認用:", WORK / "snap.jpg")
