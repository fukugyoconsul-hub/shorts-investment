# ショートのサムネイル（1080x1920）。インパクト重視：大きな数字・強い色。答え（オチ）は見せない
# 使い方: python -X utf8 build/make_thumb.py stories/<id>.json → renders/<id>_thumbnail.png
# 台本の thumb: bg=背景 / actor=ミーム（file か id・ss・h）/ top=上の黒帯の2行 / bottom=下の帯
#   真ん中は2通り: from=始まりの数字＋to=伏せた数字（数字が動く話） / big=["大きな文字1行目","2行目"]（比較・二択など。2行目は赤）
import json, sys, subprocess, shutil, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from env import FF, FONT_BOLD
from textfx import solid_text
W, H = 1080, 1920
F = lambda s: ImageFont.truetype(FONT_BOLD, s)
tw = lambda f, s: f.getbbox(s)[2] - f.getbbox(s)[0]
story = json.load(open(sys.argv[1], encoding="utf-8")); th = story["thumb"]; SID = story["id"]; WORK = ROOT / "build" / SID; WORK.mkdir(parents=True, exist_ok=True); (ROOT / "renders").mkdir(exist_ok=True)
import unicodedata
if th["actor"].get("id") and not th["actor"].get("file"):
    _c = json.load(open(ROOT / "assets/memes/catalog.json", encoding="utf-8")); _c = _c["items"] if isinstance(_c, dict) else _c
    th["actor"]["file"] = next(c["file"] for c in _c if c["id"] == th["actor"]["id"])
th["actor"]["file"] = th["actor"]["file"].removeprefix("raw/")
_fp = ROOT / "assets/memes/raw" / th["actor"]["file"]
if not _fp.exists():  # 2026-12-22: greenscreenmemes の素材はリポジトリに無いので、配布元から取る
    _sj = _fp.parent / "_source.json"; _u = json.load(open(_sj, encoding="utf-8")).get("files", {}).get(_fp.name, "") if _sj.exists() else ""
    if " | " in _u:
        import urllib.request; _fp.write_bytes(urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(_u.split(" | ")[1], safe=":/%?=&"), headers={"User-Agent": "Mozilla/5.0"}), timeout=90).read())
if not (ROOT / "assets/memes/raw" / th["actor"]["file"]).exists():
    _k = unicodedata.normalize("NFKC", th["actor"]["file"]).replace(" ", "").lower()
    th["actor"]["file"] = next(q.relative_to(ROOT / "assets/memes/raw").as_posix() for q in (ROOT / "assets/memes/raw").glob("*/*") if unicodedata.normalize("NFKC", q.relative_to(ROOT / "assets/memes/raw").as_posix()).replace(" ", "").lower() == _k)
img = Image.new("RGB", (W, H), "black")
bg = Image.open(ROOT / "assets/bg" / (th["bg"] + ".png")).convert("RGB"); sc = max(W / bg.width, H / bg.height)
bg = bg.resize((round(bg.width * sc), round(bg.height * sc))); x = (bg.width - W) // 2; bg = bg.crop((x, 0, x + W, H))
img.paste(ImageEnhance.Brightness(bg).enhance(0.55), (0, 0))
# ミーム（緑を抜いた1コマ）
a = th["actor"]; png = WORK / "_thumb_actor.png"
subprocess.run([FF, "-v", "error", "-y", "-ss", str(a["ss"]), "-i", str(ROOT / "assets/memes/raw" / a["file"]), "-frames:v", "1", str(WORK / "_thumb_src.png")])
src = np.asarray(Image.open(WORK / "_thumb_src.png").convert("RGB")).astype(int)
ring = np.concatenate([src[:6].reshape(-1, 3), src[:, :6].reshape(-1, 3), src[:, -6:].reshape(-1, 3)]); key = np.median(ring, axis=0)
d = np.abs(src - key).sum(axis=2); gr = (src[:, :, 1] > src[:, :, 0] + 40) & (src[:, :, 1] > src[:, :, 2] + 25)
alpha = np.where((d > 120) & ~gr, 255, 0).astype(np.uint8)
rgba = Image.fromarray(np.dstack([src.astype(np.uint8), alpha]), "RGBA")
from PIL import ImageFilter
rgba.putalpha(Image.fromarray(alpha).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.2)))
bb = Image.fromarray(alpha).getbbox(); act = rgba.crop(bb); k = a.get("h", 950) / act.height; act = act.resize((int(act.width * k), int(act.height * k)), Image.LANCZOS)
# 緑のふちを消す（緑が赤・青より強いところを抑える）
_a = np.asarray(act).astype(int); _a[:, :, 1] = np.minimum(_a[:, :, 1], np.maximum(_a[:, :, 0], _a[:, :, 2]) + 12); act = Image.fromarray(_a.astype(np.uint8), "RGBA")
# 下の赤帯（y 1030〜1150）に頭がかからない位置に置く（下は切れてよい）
# 端がまっすぐ切れた素材（labels.json の place.align）は、切り口を画面の端に隠す（2026-12-23）
_al = a.get("align") or next(((c.get("place") or {}).get("align") for c in (lambda j: j.get("memes", j) if isinstance(j, dict) else j)(json.load(open(ROOT / "assets/memes/catalog.json", encoding="utf-8"))) if c["file"].removeprefix("raw/") == a["file"]), None)
_ax = W - act.width + 6 if _al == "right" else -6 if _al == "left" else (W - act.width) // 2
img.paste(act, (_ax, max(H - act.height + 40, 1170)), act)
dr = ImageDraw.Draw(img)
def put(text, f, cy, fill, sw=0, sf=None):
    """文字の見た目（字形の外枠）の中心を (横の真ん中, cy) に置く。書体によって字の上下の余白が違うので、決まった y に置くとずれる
    （cy は HG創英角ゴシックUB で作っていたときの見た目の中心に合わせてある）"""
    l, t, r, b = f.getbbox(text, stroke_width=sw)
    if sw >= 10:  # 太いふちは閉じた穴（8・年・円の中）をふちの色で埋める（make_short と同じ）
        solid_text(img, (W / 2 - (l + r) / 2, cy - (t + b) / 2), text, f, fill, [(sw, sf)]); return
    dr.text((W / 2 - (l + r) / 2, cy - (t + b) / 2), text, font=f, fill=fill, stroke_width=sw, stroke_fill=sf)
def fit_h(f, text, maxh, sw=0):
    """高さが maxh を超えない大きさに縮める"""
    while (lambda bb: bb[3] - bb[1])(f.getbbox(text, stroke_width=sw)) > maxh: f = F(f.size - 4)
    return f
# 上の黒帯
dr.rectangle((0, 0, W, 330), fill="black")
for i, (line, col) in enumerate(zip(th["top"], ["white", "#ffe100"])):
    s = 120
    while tw(F(s), line) > W - 60: s -= 4
    put(line, fit_h(F(s), line, 140, 6), 90 + i * 150, col, 6, "#b00000" if i else "black")
if th.get("big"):
    # 大きな文字（比較・二択など）: 白い箱に1行目、その下に赤い2行目
    l1 = th["big"][0]; f1 = F(150)
    while tw(f1, l1) > W - 140: f1 = F(f1.size - 6)
    dr.rounded_rectangle((40, 380, W - 40, 600), 36, fill="white", outline="black", width=8)
    put(l1, fit_h(f1, l1, 180), 485, "black")
    if len(th["big"]) > 1:
        l2 = th["big"][1]; f2 = F(200)
        while tw(f2, l2) > W - 60: f2 = F(f2.size - 6)
        put(l2, fit_h(f2, l2, 250, 12), 741, "#ff2020", 12, "white")
    fb = F(84); sb = th["bottom"]
    while tw(fb, sb) > W - 60: fb = F(fb.size - 4)
    dr.rectangle((0, 1030, W, 1150), fill="#e01e1e")
    put(sb, fit_h(fb, sb, 96, 4), 1089, "white", 4, "#600000")
    out = ROOT / "renders" / f"{SID}_thumbnail.png"; img.save(out); print(out); raise SystemExit
# 数字: 始まり → 伏せた数字
f1 = F(150); s1 = th["from"]
dr.rounded_rectangle((40, 380, W - 40, 600), 36, fill="white", outline="black", width=8)
while tw(f1, s1) > W - 140: f1 = F(f1.size - 6)
put(s1, fit_h(f1, s1, 180, 4), 485, "#18a34a", 4, "black")
dr.polygon([(W // 2 - 90, 630), (W // 2 + 90, 630), (W // 2, 740)], fill="#ffe100", outline="black")
f2 = F(210); s2 = th["to"]
while tw(f2, s2) > W - 60: f2 = F(f2.size - 6)
put(s2, fit_h(f2, s2, 250, 12), 866, "#ff2020", 12, "white")
# 下の帯
fb = F(84); sb = th["bottom"]
while tw(fb, sb) > W - 60: fb = F(fb.size - 4)
dr.rectangle((0, 1030, W, 1150), fill="#e01e1e")
put(sb, fit_h(fb, sb, 96, 4), 1089, "white", 4, "#600000")
out = ROOT / "renders" / f"{SID}_thumbnail.png"; img.save(out); print(out)
