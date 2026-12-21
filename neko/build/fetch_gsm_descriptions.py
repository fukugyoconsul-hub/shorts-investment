# greenscreenmemes.com の各記事の説明文（何が起きる動画か・作り手がどんな場面に使うか）を集める → research/gsm_descriptions.json
# ミームの選び方のリサーチ用（2026-12-22 ユーザー「もっと、色んなミーム動画をリサーチして、PDCA回してみてね」）
import json, pathlib, re, html, time, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent
items = json.load(open(ROOT / "research/gsm_animals.json", encoding="utf-8"))
# 手元（またはクラウドの一時フォルダ）に取れた素材の記事を先に（_source.json にある記事）
_src = json.load(open(ROOT / "assets/memes/raw/greenscreenmemes/_source.json", encoding="utf-8")).get("files", {}) if (ROOT / "assets/memes/raw/greenscreenmemes/_source.json").exists() else {}
_have = {v.split(" | ")[0].split(" (")[0] for v in _src.values()}
items = [x for x in items if x["page"] in _have] + ([x for x in items if x["page"] not in _have] if "--all" in __import__("sys").argv else [])
op = ROOT / "research/gsm_descriptions.json"; out = json.load(open(op, encoding="utf-8")) if op.exists() else {}
n = 0
for x in items:
    if x["page"] in out: continue
    try:
        s = urllib.request.urlopen(urllib.request.Request(x["page"], headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read().decode("utf-8", "ignore")
        d = re.search(r'"description":"((?:[^"\\]|\\.)*)"', s)
        tags = sorted(set(re.findall(r'rel="tag">([^<]+)<', s)))[:12]
        out[x["page"]] = {"title": x["title"], "desc": html.unescape(json.loads('"' + d.group(1) + '"')) if d else "", "tags": tags}
        n += 1
    except Exception as e:
        out[x["page"]] = {"title": x["title"], "error": str(e)[:80]}
    if n % 50 == 0: json.dump(out, open(op, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    time.sleep(0.8)
json.dump(out, open(op, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("説明文", sum(1 for v in out.values() if v.get("desc")), "本 / 失敗", sum(1 for v in out.values() if v.get("error")))
