# 素材の中身を調べる（長さ・大きさ・音の有無）。raw/<配布元>/ の全ファイルが対象。確認用の縮小画像も作る
import json, subprocess, pathlib, hashlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "assets/memes/raw"; TMP = ROOT / "assets/memes/_peek"; TMP.mkdir(exist_ok=True)
out = {}
for p in sorted(RAW.glob("*/*")):
    if p.suffix.lower() not in (".mp4", ".webm", ".mov", ".gif"): continue
    key = p.parent.name + "/" + p.name
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)], capture_output=True, text=True, encoding="utf-8").stdout or "{}")
    v = next((s for s in pr.get("streams", []) if s["codec_type"] == "video"), None)
    if not v: out[key] = {"error": "動画として読めない"}; continue
    dur = float(pr.get("format", {}).get("duration", 0) or 0)
    th = TMP / ("p_" + hashlib.md5(key.encode()).hexdigest()[:10] + ".jpg")
    if not th.exists(): subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur*0.4:.2f}", "-i", str(p), "-frames:v", "1", "-vf", "scale=240:-2", str(th)])
    out[key] = {"sec": round(dur, 1), "w": v.get("width"), "h": v.get("height"), "audio": any(s["codec_type"] == "audio" for s in pr.get("streams", [])), "peek": th.name}
json.dump(out, open(ROOT / "assets/memes/_inspect.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out), "本を確認")
