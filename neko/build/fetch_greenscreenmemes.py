# greenscreenmemes.com の動物ミームを手元に集める（2026-12-22 ユーザー「もっと他にもたくさんの素材があったでしょ？全部ダウンロードしてないの？」）
# 一覧: research/gsm_animals.json（サイトの video-sitemap1〜8 から、題名に動物の名前がある動画を抜き出したもの）
# 使い方: python -X utf8 -I build/fetch_greenscreenmemes.py [--limit N]  → assets/memes/raw/greenscreenmemes/<記事のスラッグ>.mp4
#   既にあるファイルは飛ばす。1本ごとに少し待つ（サイトに負担をかけない）。取れなかったものは _fetch_log.json に残す
#   素材の生ファイルは公開リポジトリに入れない（.gitignore 済み）。クラウドは書き出しのときに必要な分だけここから取る（make_short.py）
import json, pathlib, re, sys, time, urllib.request, urllib.parse
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/memes/raw/greenscreenmemes"; OUT.mkdir(parents=True, exist_ok=True)
items = [x for x in json.load(open(ROOT / "research/gsm_animals.json", encoding="utf-8")) if x.get("mp4") and x["mp4"].endswith(".mp4") and "cloudflarestream" not in x["mp4"]]
if "--reverse" in sys.argv: items = items[::-1]  # 2本目を後ろから並べて動かすとき（_source は最後に --rebuild でまとめ直す）
lim = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else len(items)
have = {p.name.lower() for p in OUT.glob("*.mp4")}
src = json.load(open(OUT / "_source.json", encoding="utf-8")) if (OUT / "_source.json").exists() else {}
known = {v.split(" (")[0] for v in src.get("files", {}).values()}
if "--rebuild" in sys.argv:  # 手元にあるファイルから _source.json を作り直す
    files = {p.name for p in OUT.glob("*.mp4")}
    for x in items:
        slug = re.sub(r"[^a-z0-9-]", "", x["page"].rstrip("/").split("/")[-1].lower())[:90] or "x"
        if slug + ".mp4" in files: src.setdefault("files", {})[slug + ".mp4"] = x["page"] + " | " + x["mp4"]
    json.dump(src, open(OUT / "_source.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("作り直し", len(src["files"]), "本"); sys.exit()
SRCF = OUT / ("_source_rev.json" if "--reverse" in sys.argv else "_source.json")
log, n = [], 0
for x in items:
    if n >= lim: break
    slug = re.sub(r"[^a-z0-9-]", "", x["page"].rstrip("/").split("/")[-1].lower())[:90] or "x"
    if x["page"] in known or (slug + ".mp4") in have or x["mp4"].split("/")[-1].lower() in have: continue
    p = OUT / (slug + ".mp4")
    if p.exists(): continue  # もう1本の取得が先に取ったもの
    try:
        data = urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(x["mp4"], safe=":/%?=&"), headers={"User-Agent": "Mozilla/5.0"}), timeout=90).read()
        if len(data) < 20000: raise ValueError(f"小さすぎる {len(data)}B")
        p.write_bytes(data); have.add(p.name); n += 1
        src.setdefault("files", {})[p.name] = x["page"] + " | " + x["mp4"]
        print(f"{n:4d} {len(data)/1e6:5.1f}MB {p.name}", flush=True)
    except Exception as e:
        log.append({"page": x["page"], "mp4": x["mp4"], "error": str(e)[:120]})
    time.sleep(0.6)
    if n % 25 == 0: json.dump(src, open(SRCF, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(src, open(SRCF, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(log, open(OUT / ("_fetch_log_rev.json" if "--reverse" in sys.argv else "_fetch_log.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("取得", n, "本 / 失敗", len(log), "本")
