# 新しく集めた素材（labels.json にまだ無いもの）を、ラベル付けのための一覧画像にする。音は再生しない
# 使い方: python -X utf8 -I build/label_sheets.py <配布元> [1枚の本数=24]  → build/_label/<配布元>_NN.jpg と build/_label/<配布元>.json
#   1本＝1行: 20%・50%・80%のコマ、題名（記事のスラッグ）、長さ・大きさ・音の大きさ・緑の割合（低い＝背景が緑でなく抜けない）
import json, sys, subprocess, pathlib, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from env import FF, FFPROBE, FONT_LABEL
src = sys.argv[1]; per = int(sys.argv[2]) if len(sys.argv) > 2 else 24
RAW = ROOT / "assets/memes/raw" / src; OUT = ROOT / "build/_label"; OUT.mkdir(parents=True, exist_ok=True)
labels = json.load(open(ROOT / "assets/memes/labels.json", encoding="utf-8"))
cache_p = OUT / f"{src}.json"; cache = json.load(open(cache_p, encoding="utf-8")) if cache_p.exists() else {}
f14, f18 = ImageFont.truetype(FONT_LABEL, 14), ImageFont.truetype(FONT_LABEL, 18)
todo = [p for p in sorted(RAW.glob("*.mp4")) if f"{src}/{p.name}" not in labels]
for p in todo:
    if p.name in cache: continue
    pr = json.loads(subprocess.run([FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)], capture_output=True, text=True, encoding="utf-8").stdout or "{}")
    v = next((s for s in pr.get("streams", []) if s["codec_type"] == "video"), None)
    if not v: cache[p.name] = {"error": "読めない"}; continue
    sec = float(pr.get("format", {}).get("duration", 0) or 0); fr = []
    for k, t in enumerate((0.2, 0.5, 0.8)):
        o = OUT / "_f" / f"{p.stem[:60]}_{k}.jpg"; o.parent.mkdir(exist_ok=True)
        if not o.exists(): subprocess.run([FF, "-v", "error", "-y", "-ss", f"{sec*t:.2f}", "-i", str(p), "-frames:v", "1", "-vf", "scale=200:200:force_original_aspect_ratio=decrease", str(o)])
        fr.append(o.name)
    try:
        a = np.asarray(Image.open(OUT / "_f" / fr[1]).convert("RGB")).astype(int)
        g = float(((a[..., 1] > 120) & (a[..., 1] > a[..., 0] + 40) & (a[..., 1] > a[..., 2] + 40)).mean())
    except Exception: g = 0
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", str(p), "-af", "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    m = re.search(r"mean_volume: (-?[\d.]+)", r.stderr)
    cache[p.name] = {"sec": round(sec, 1), "w": v.get("width"), "h": v.get("height"), "green": round(g, 2), "vol": float(m.group(1)) if m else None, "frames": fr}
json.dump(cache, open(cache_p, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
rows = [(p.name, cache[p.name]) for p in todo if "error" not in cache.get(p.name, {"error": 1})]
for s in range(0, len(rows), per):
    part = rows[s:s + per]; RH = 210
    sheet = Image.new("RGB", (2 * (620 + 640), (len(part) + 1) // 2 * RH), "white"); d = ImageDraw.Draw(sheet)
    for j, (name, x) in enumerate(part):
        X, Y = (j % 2) * 1260, (j // 2) * RH
        d.text((X + 4, Y + 4), f"{s + j + 1:03d}", fill="red", font=f18)
        t = name[:-4].replace("-green-screen", "").replace("-meme", "").replace("-", " ")
        for li in range(4): d.text((X + 4, Y + 30 + li * 20), t[li * 32:(li + 1) * 32], fill="black", font=f14)
        d.text((X + 4, Y + 120), f"{x['sec']}秒 {x['w']}x{x['h']}", fill="black", font=f14)
        d.text((X + 4, Y + 140), f"緑 {x['green']}  音 {x['vol']}dB", fill=(0, 140, 0) if x["green"] >= 0.25 else (200, 0, 0), font=f14)
        for k, fn in enumerate(x["frames"]):
            try: im = Image.open(OUT / "_f" / fn).convert("RGB")
            except Exception: continue
            sheet.paste(im, (X + 230 + k * 205 + (200 - im.width) // 2, Y + 5 + (200 - im.height) // 2))
    sheet.save(OUT / f"{src}_{s // per + 1:02d}.jpg", quality=80)
json.dump([n for n, _ in rows], open(OUT / f"{src}_order.json", "w", encoding="utf-8"), ensure_ascii=False)
print(len(rows), "本を", (len(rows) + per - 1) // per, "枚に")
