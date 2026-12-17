# memesstyle.com の一覧ページに出ている直接ダウンロードのリンク（配布用）だけを落とす
# 使い方: python -X utf8 -I build/fetch_memesstyle_direct.py <一覧ページのHTMLのフォルダ> → assets/memes/raw/memesstyle/
import sys, re, glob, urllib.parse, urllib.request, pathlib, json
src = sys.argv[1]; out = pathlib.Path(__file__).resolve().parent.parent / "assets/memes/raw/memesstyle"; out.mkdir(parents=True, exist_ok=True)
urls = {}
for f in glob.glob(src + "/list*.html"):
    s = open(f, encoding="utf-8", errors="ignore").read().replace('\\"', '"')
    for u in re.findall(r'https://pub-d81332ee385741718118505c735e2f46\.r2\.dev/downloads(?:%2F|/)[^"\\]+?\.mp4', s):
        urls[urllib.parse.unquote(re.split(r"downloads(?:%2F|/)", u)[1])] = u
log = []
for name, u in sorted(urls.items()):
    p = out / name.replace("/", "_")
    if not p.exists():
        ok = False
        for cand in ["https://pub-d81332ee385741718118505c735e2f46.r2.dev/downloads/" + urllib.parse.quote(name),
                     "https://pub-d81332ee385741718118505c735e2f46.r2.dev/downloads%2F" + urllib.parse.quote(name)]:
            try:
                p.write_bytes(urllib.request.urlopen(urllib.request.Request(cand, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()); ok = True; break
            except Exception as e: err = str(e)
        if not ok:
            print("  取れない:", name, err); log.append({"file": None, "name": name, "url": u, "error": err}); continue
    log.append({"file": p.name, "url": u, "bytes": p.stat().st_size})
    print(f"{p.stat().st_size/1e6:5.2f}MB {p.name}")
json.dump(log, open(out / "_source.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(log), "本")
