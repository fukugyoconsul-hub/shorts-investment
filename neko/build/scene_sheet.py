# 場面ごとのコマの一覧（1場面1コマ・場面の60%の位置）。セリフとミームの気持ちが合っているかを1枚で確かめる
# 使い方: python -X utf8 build/scene_sheet.py stories/<id>.json [...]  → build/<id>/scenes.jpg（台本ごと）
#   環境変数 RDIR で動画の場所を変えられる（既定は renders/）。PER で1行のコマ数（既定 12）
# 2026-12-18 追加: snap.jpg（数コマ）だけでは「喜びの場面に叫んで見える猫」「音でしか叫ばない素材」などを見落とした
import json, os, pathlib, shutil, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = shutil.which("ffmpeg") or "ffmpeg"
RDIR = pathlib.Path(os.environ.get("RDIR", str(ROOT / "renders")))
PER = int(os.environ.get("PER", "12")); W, H = 216, 384
FONTS = ["C:/Windows/Fonts/meiryob.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"]
fnt = next((ImageFont.truetype(f, 14) for f in FONTS if os.path.exists(f)), ImageFont.load_default())

for p in sys.argv[1:]:
    s = json.load(open(ROOT / p if not os.path.isabs(p) else p, encoding="utf-8")); sid = s["id"]
    work = ROOT / "build" / sid; work.mkdir(parents=True, exist_ok=True)
    t = 0; cells = []
    for i, b in enumerate(s["beats"]):
        tm = t + b["dur"] * 0.6; t += b["dur"]
        o = work / f"_scene_{i:02d}.png"
        subprocess.run([FF, "-v", "error", "-y", "-nostdin", "-ss", f"{tm:.2f}", "-i", str(RDIR / f"{sid}.mp4"), "-frames:v", "1", "-vf", f"scale={W}:{H}", str(o)], check=True)
        ids = ",".join(a["id"] for a in b.get("actors", []))
        cells.append((Image.open(o).convert("RGB"), f"{i+1:02d} {b.get('tag', '')} {ids}"))
    rows = [cells[k:k + PER] for k in range(0, len(cells), PER)]
    sh = Image.new("RGB", (PER * (W + 4), len(rows) * (H + 20)), "white"); d = ImageDraw.Draw(sh)
    for r, row in enumerate(rows):
        for j, (im, cap) in enumerate(row):
            x, y = j * (W + 4), r * (H + 20)
            d.text((x + 2, y + 1), cap[:22], fill="red", font=fnt); sh.paste(im, (x, y + 20))
    sh.save(work / "scenes.jpg", quality=85); print(work / "scenes.jpg", sh.size, f"{t:.1f}秒 {len(cells)}場面")
