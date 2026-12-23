# ミーム素材の中身を確かめる一覧（台本の ss・dur を決めるため）。音は再生しない
# 使い方: python -X utf8 build/meme_sheet.py m006 m027 ...   → build/_memes/sheet.jpg
#   素材ごとに1行: 0.5秒おきのコマ（最大16コマ）と、そのコマの0.5秒間の音の大きさ（dB。-40より小さい＝ほぼ無音）
#   「曲」の目安: 音の大きいコマが続く。「効果音」: 大きいコマが飛び飛び
import json, sys, subprocess, shutil, pathlib, re
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from env import FF, FONT_LABEL
C = json.load(open(ROOT / "assets/memes/catalog.json", encoding="utf-8")); C = C["items"] if isinstance(C, dict) else C
OUT = ROOT / "build/_memes"; OUT.mkdir(parents=True, exist_ok=True)
fz = ImageFont.truetype(FONT_LABEL, 18); fs = ImageFont.truetype(FONT_LABEL, 14)
TW, TH, N = 160, 90, 16
rows = []
for mid in sys.argv[1:]:
    c = next((x for x in C if x["id"] == mid), None)
    if not c: print("ない:", mid); continue
    _fp = ROOT / "assets/memes" / c["file"]
    if not _fp.exists():  # 2026-12-22: greenscreenmemes の素材はリポジトリに無いので、配布元から取る（_source.json の mp4 の URL）
        _sj = _fp.parent / "_source.json"; _u = json.load(open(_sj, encoding="utf-8")).get("files", {}).get(_fp.name, "") if _sj.exists() else ""
        if " | " in _u:
            import urllib.request; _fp.write_bytes(urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(_u.split(" | ")[1], safe=":/%?=&"), headers={"User-Agent": "Mozilla/5.0"}), timeout=90).read())
    src = str(ROOT / "assets/memes" / c["file"]); sec = c["sec"]; step = 0.5 if sec <= 8 else sec / N
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", src, "-af", f"asetnsamples={int(48000 * step)},astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level",
                        "-vn", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    lv = [float(x) if x != "-inf" else -99 for x in re.findall(r"RMS_level=(-?[\d.]+|-inf)", r.stderr)]
    times = [round(k * step, 2) for k in range(N) if k * step < sec - 0.1]
    row = Image.new("RGB", (240 + len(times) * (TW + 4), TH + 44), "white"); d = ImageDraw.Draw(row)
    d.text((4, 4), mid, fill="red", font=fz); d.text((4, 30), c["name"][:12], fill="black", font=fs); d.text((4, 50), f"{sec}秒 {c['freshness']}", fill="black", font=fs)
    d.text((4, 70), ("曲入り? " if "曲" in c.get("note", "") else "") + ",".join(c["emotions"]), fill="black", font=fs)
    for k, t in enumerate(times):
        o = OUT / f"_{mid}_{k:02d}.jpg"
        subprocess.run([FF, "-v", "error", "-y", "-ss", f"{t}", "-i", src, "-frames:v", "1", "-vf", f"scale={TW}:{TH}:force_original_aspect_ratio=decrease,pad={TW}:{TH}:-1:-1:white", str(o)])
        X = 240 + k * (TW + 4)
        if o.exists(): row.paste(Image.open(o).convert("RGB"), (X, 0))
        db = lv[k] if k < len(lv) else -99
        d.text((X + 2, TH + 4), f"{t}s", fill="black", font=fs); d.text((X + 2, TH + 22), f"{db:.0f}dB", fill="#d00000" if db > -30 else ("#888888" if db < -40 else "black"), font=fs)
    rows.append(row)
W = max(r.width for r in rows); sh = Image.new("RGB", (W, sum(r.height + 6 for r in rows)), "#dddddd"); y = 0
for r in rows: sh.paste(r, (0, y)); y += r.height + 6
sh.save(OUT / "sheet.jpg", quality=85); print(OUT / "sheet.jpg", sh.size)
