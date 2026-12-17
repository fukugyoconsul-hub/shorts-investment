# 素材の鮮度チェック（ユーザー指定の選定基準 2026-12-17）
#   新しく作る動画に入れる素材は「直近（半年〜1年）で、色んな人がその素材で動画を出しているか＝流行が廃れていないか」で選ぶ
# 測り方:
#   A) YouTube公式APIの検索（ミーム名で直近365日のショートを新しい順に50本）→ タイトル・説明・タグに名前が入っている動画だけ数える
#      n90 / n180 / n365 = その期間に投稿した「別々のチャンネル」の数。span50 = 50本が何日で埋まったか（短いほど今まさに使われている）
#      per30 = 30日あたりの投稿本数のおおよそ（勢い）。検索で名前の入った動画が0件のものは検索語が合っていないので「未確認」にして q を直す
#   B) 週次リサーチの一覧画像で目視した使用例（research/sightings.json）。名前のない汎用の動き（寝る・パソコン等）はこちらだけで判断
# 判定（素材の使い方）:
#   現役 … 直近180日に5チャンネル以上 → 主役に使ってよい
#   下火 … 直近180日は4以下だが365日では5以上 → 脇役・一瞬だけ
#   少ない … どちらも4以下 → 使わない
#   未確認 … 汎用の動きでまだ目視の記録がない → 背景・脇役だけ（主役にしない）
# 1回の検索は100ユニット（1日の上限1万）。古い順に --limit 件だけ調べ、毎週少しずつ全体を回す
# 使い方: python -X utf8 build/meme_freshness.py [--limit 15]
import json, os, sys, datetime, urllib.request, urllib.parse, statistics as st, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
LIMIT = int(sys.argv[sys.argv.index("--limit")+1]) if "--limit" in sys.argv else 15
labels = json.load(open(ROOT / "assets/memes/labels.json", encoding="utf-8"))
wanted = json.load(open(ROOT / "research/wanted_memes.json", encoding="utf-8"))
fp = ROOT / "research/freshness.json"; fresh = json.load(open(fp, encoding="utf-8")) if fp.exists() else {}
sp = ROOT / "research/sightings.json"; sights = json.load(open(sp, encoding="utf-8")) if sp.exists() else []
targets = {}
for k, v in list(labels.items()) + [(None, w) for w in wanted.values()]:
    if v.get("q"): targets.setdefault(v["meme"], {"q": v["q"], "must": v["must"]})
order = sorted(targets, key=lambda m: fresh.get(m, {}).get("checked", ""))[:LIMIT]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from env import yt_access_token, FONT_LABEL
tok = yt_access_token()
def api(path, **q):
    return json.load(urllib.request.urlopen(urllib.request.Request("https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(q), headers={"Authorization": "Bearer " + tok}), timeout=60))
now = datetime.datetime.now(datetime.timezone.utc); today = datetime.date.today().isoformat()  # 日付は日本時間
after = (now - datetime.timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
for m in order:
    t = targets[m]
    try:
        ids = [it["id"]["videoId"] for it in api("search", part="snippet", q=t["q"], type="video", videoDuration="short", order="date", publishedAfter=after, maxResults=50).get("items", [])]
        vids = api("videos", part="snippet,statistics", id=",".join(ids))["items"] if ids else []
    except Exception as e:
        print("失敗", m, e); continue
    hits = []
    for v in vids:
        s = v["snippet"]; text = (s["title"] + " " + s.get("description", "") + " " + " ".join(s.get("tags", []))).lower()
        if any(w.lower() in text for w in t["must"]):
            age = (now - datetime.datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00"))).days
            hits.append({"ch": s["channelId"], "age": age, "views": int(v["statistics"].get("viewCount", 0))})
    def nch(days): return len({h["ch"] for h in hits if h["age"] <= days})
    ages = sorted(h["age"] for h in hits)
    fresh[m] = {"q": t["q"], "checked": today, "found": len(ids), "matched": len(hits), "n90": nch(90), "n180": nch(180), "n365": nch(365),
                "span50": (max(ages) if len(ids) >= 50 and ages else None), "per30": (round(len(hits) / max(max(ages), 1) * 30) if ages else 0), "median_views_180": int(st.median([h["views"] for h in hits if h["age"] <= 180])) if nch(180) else 0}
    print(m, fresh[m])
# 判定（API と 目視の多いほう）
cut180 = (now - datetime.timedelta(days=180)).date().isoformat(); cut365 = (now - datetime.timedelta(days=365)).date().isoformat()
allm = set(targets) | {v.get("meme") for v in labels.values() if v.get("meme")} | {s["meme"] for s in sights}
for m in allm:
    f = fresh.setdefault(m, {})
    s180 = len({s["channel"] for s in sights if s["meme"] == m and s["date"] >= cut180}); s365 = len({s["channel"] for s in sights if s["meme"] == m and s["date"] >= cut365})
    c180 = max(f.get("n180", 0), s180); c365 = max(f.get("n365", 0), s365); f["seen180"] = s180
    if ("checked" not in f or not f.get("matched")) and s180 == 0: f["status"] = "未確認"  # 検索で0件＝検索語が合っていない
    elif c180 >= 5: f["status"] = "現役"
    elif c365 >= 5: f["status"] = "下火"
    else: f["status"] = "少ない" if "checked" in f else ("未確認" if s180 < 5 else "現役")
json.dump(fresh, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("調べた", len(order), "/ 対象", len(targets), "/ 判定", {k: sum(1 for f in fresh.values() if f.get("status") == k) for k in ["現役", "下火", "少ない", "未確認"]})
