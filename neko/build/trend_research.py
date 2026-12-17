# 動物ミームの流行リサーチ（定期実行用。読み取りだけ・投稿はしない）
# 1) YouTube公式APIで、直近の「猫ミーム／動物ミーム」系ショートを検索し、1日あたりの再生が多い順に並べる
# 2) 上位の動画のコマ画像（表紙・25/50/75%）を集め、字幕をOCRし、一覧画像を作る（人＝Claudeが見て型と新しいミームを判断する）
# 3) 前回との差（新しく伸びたチャンネル・題材の言葉）を出す
# 4) 素材サイト（memesstyle.com の一覧ページ）に新しい配布素材があれば保存する
# 使い方: python -X utf8 build/trend_research.py [--days 14] [--top 36]
# 出力: research/<日付>/data.json・sheet_*.jpg・summary.md
import json, os, re, sys, io, glob, datetime, subprocess, urllib.request, urllib.parse, statistics as st, pathlib
from collections import Counter
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]; DAYS = int(args[args.index("--days")+1]) if "--days" in args else 14; TOP = int(args[args.index("--top")+1]) if "--top" in args else 36
today = datetime.date.today(); OUT = ROOT / "research" / today.isoformat(); (OUT / "frames").mkdir(parents=True, exist_ok=True)
QUERIES = ["猫ミーム", "動物ミーム", "猫ミーム お金", "猫ミーム 会社員", "猫ミーム 副業", "猫ミーム 投資", "猫ミーム 税金", "猫ミーム 年収", "猫ミーム あるある", "犬ミーム"]
WATCH = json.loads((ROOT / "research/watch_channels.json").read_text(encoding="utf-8")) if (ROOT / "research/watch_channels.json").exists() else {"UCIC1DBQawpXnEXw4lSJcUIA": "ほのぼの猫ミーム"}

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from env import yt_access_token, FONT_LABEL
tok = yt_access_token()
def api(path, **q):
    return json.load(urllib.request.urlopen(urllib.request.Request("https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(q), headers={"Authorization": "Bearer " + tok}), timeout=60))
after = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
found = {}
for qq in QUERIES:  # search.list は1回100ユニット
    r = api("search", part="snippet", q=qq, type="video", videoDuration="short", order="viewCount", publishedAfter=after, regionCode="JP", relevanceLanguage="ja", maxResults=50)
    for it in r.get("items", []): found.setdefault(it["id"]["videoId"], set()).add(qq)
for cid in WATCH:  # 見張っているチャンネルの新着（1ユニット）
    up = "UU" + cid[2:]
    try:
        for it in api("playlistItems", part="contentDetails", playlistId=up, maxResults=30)["items"]:
            if it["contentDetails"].get("videoPublishedAt", "") >= after: found.setdefault(it["contentDetails"]["videoId"], set()).add("watch")
    except Exception as e: print("watch失敗", cid, e)
ids = list(found); vids = []
for i in range(0, len(ids), 50):
    vids += api("videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i+50]))["items"]
def sec(p):
    m = re.match(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", p); return int(m[1] or 0)*3600 + int(m[2] or 0)*60 + int(m[3] or 0)
now = datetime.datetime.now(datetime.timezone.utc); rows = []
for v in vids:
    s = sec(v["contentDetails"]["duration"])
    if s == 0 or s > 180: continue
    pub = datetime.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00")); age = max((now - pub).total_seconds() / 86400, 0.5)
    vw = int(v["statistics"].get("viewCount", 0))
    rows.append({"id": v["id"], "title": v["snippet"]["title"], "channel": v["snippet"]["channelTitle"], "channelId": v["snippet"]["channelId"], "published": v["snippet"]["publishedAt"][:10],
                 "sec": s, "views": vw, "perDay": round(vw / age), "likes": int(v["statistics"].get("likeCount", 0)), "comments": int(v["statistics"].get("commentCount", 0)),
                 "tags": v["snippet"].get("tags", [])[:15], "queries": sorted(found[v["id"]])})
rows.sort(key=lambda r: -r["perDay"]); top = rows[:TOP]
# コマ画像
def grab(vid, q):
    p = OUT / "frames" / f"{vid}_{q}.jpg"
    if p.exists(): return p
    for qq in ([q, "oardefault", "maxresdefault"] if q == "oar2" else [q, q.replace("maxres", "sd"), q.replace("maxres", "hq")]):
        try:
            im = Image.open(io.BytesIO(urllib.request.urlopen(f"https://i.ytimg.com/vi/{vid}/{qq}.jpg", timeout=30).read())).convert("RGB")
            if im.width > im.height: w = round(im.height*9/16); x = (im.width-w)//2; im = im.crop((x, 0, x+w, im.height))
            im.save(p, quality=88); return p
        except Exception: pass
for r in top:
    for q in ["oar2", "maxres1", "maxres2", "maxres3"]: grab(r["id"], q)
# OCR（Windows標準・日本語）
if os.name == "nt":  # Windows 標準の OCR。クラウド（Linux）では使わず、一覧画像を Claude が目で読む
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "build/ocr.ps1"), "-Dir", str(OUT / "frames"), "-Out", str(OUT / "ocr_raw.json")], capture_output=True)
ocr = {}
if (OUT / "ocr_raw.json").exists():
    raw = json.load(open(OUT / "ocr_raw.json", encoding="utf-8-sig")); cj = r"[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef！？、。・ー]"
    for k, v in raw.items():
        ocr.setdefault(k.split("_")[0] if not k.startswith("_") else k, []).extend(re.sub(rf"(?<={cj}) (?={cj})", "", x) for x in (v or []))
for r in top: r["ocr"] = ocr.get(r["id"], [])[:30]
# 一覧画像（1枚に12本）
font = ImageFont.truetype(FONT_LABEL, 15); W, H = 135, 240
for s in range(0, len(top), 12):
    sheet = Image.new("RGB", (3*(W*4+10), 4*(H+22)), "white"); dr = ImageDraw.Draw(sheet)
    for k, r in enumerate(top[s:s+12]):
        x0, y0 = (k % 3)*(W*4+10), (k//3)*(H+22)
        for j, q in enumerate(["oar2", "maxres1", "maxres2", "maxres3"]):
            p = OUT / "frames" / f"{r['id']}_{q}.jpg"
            if p.exists(): sheet.paste(Image.open(p).convert("RGB").resize((W, H)), (x0 + j*W, y0 + 20))
        dr.text((x0+2, y0+1), f"{s+k+1:02d} {r['perDay']/1e4:,.1f}万/日 {r['views']/1e4:,.0f}万 {r['sec']}s {r['channel'][:8]}", fill="black", font=font)
    sheet.save(OUT / f"sheet_{s//12+1}.jpg", quality=85)
# 前回との差
prev = sorted(p for p in (ROOT / "research").glob("20*/data.json") if p.parent != OUT)
prev_ch = set()
if prev: prev_ch = {r["channelId"] for r in json.load(open(prev[-1], encoding="utf-8"))["top"]}
ch_cnt = Counter(r["channelId"] for r in top); ch_name = {r["channelId"]: r["channel"] for r in top}
new_ch = [(ch_name[c], c, n) for c, n in ch_cnt.most_common() if c not in prev_ch and c not in WATCH]
# 見張り先を自動で増やす（上位に2本以上入った新しいチャンネル）
for name, c, n in new_ch:
    if n >= 2: WATCH[c] = name
(ROOT / "research/watch_channels.json").write_text(json.dumps(WATCH, ensure_ascii=False, indent=1), encoding="utf-8")
words = Counter(w for r in top for w in re.findall(r"[ぁ-んァ-ヶ一-龠A-Za-z0-9]{2,}", re.sub(r"#\S+|【猫ミーム】", "", r["title"])))
# 素材サイトの新着（一覧ページの配布リンク）
new_mat = []
try:
    src = ROOT / "assets/memes/raw/memesstyle/_source.json"; known = {x.get("name") or x.get("file") for x in json.load(open(src, encoding="utf-8"))}
    tmp = OUT / "memesstyle"; tmp.mkdir(exist_ok=True)
    for i, suf in enumerate(["", "?page=2", "?page=3", "?page=4", "?page=5", "?page=6", "?page=7", "?page=8"]):
        (tmp / f"list{i}.html").write_bytes(urllib.request.urlopen(urllib.request.Request("https://www.memesstyle.com/cat-meme-list" + suf, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
    before = set(os.listdir(ROOT / "assets/memes/raw/memesstyle"))
    subprocess.run([sys.executable, "-X", "utf8", "-I", str(ROOT / "build/fetch_memesstyle_direct.py"), str(tmp)], capture_output=True)
    new_mat = sorted(set(os.listdir(ROOT / "assets/memes/raw/memesstyle")) - before - {"_source.json"})
except Exception as e: new_mat = ["（確認失敗: " + str(e)[:80] + "）"]
data = {"date": today.isoformat(), "days": DAYS, "queries": QUERIES, "searched": len(rows), "top": top, "new_channels": new_ch, "title_words": words.most_common(40), "new_materials": new_mat}
(OUT / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
md = [f"# 動物ミームの流行リサーチ {today}（直近{DAYS}日のショート）", "", f"- 検索で見つかった本数: {len(rows)}（上位{len(top)}本を一覧画像に）", f"- 1日あたり再生の中央値（上位）: {st.median(r['perDay'] for r in top):,.0f} 回" if top else "", "",
      "## 1日あたり再生の上位", "", "| # | 1日あたり | 再生 | 秒 | チャンネル | タイトル |", "|---|---|---|---|---|---|"]
md += [f"| {i+1} | {r['perDay']:,} | {r['views']:,} | {r['sec']} | {r['channel']} | {r['title'][:50]} |" for i, r in enumerate(top)]
md += ["", "## 前回の上位にいなかったチャンネル", ""] + [f"- {n}（{k}本）" for n, c, k in new_ch[:15]]
md += ["", "## タイトルに多い言葉", "", "、".join(f"{w}({n})" for w, n in words.most_common(30)), "", "## 素材サイトの新着", ""] + ([f"- {x}" for x in new_mat] or ["- なし"])
md += ["", "## 分析（Claudeが一覧画像を見て書く）", "", "- 伸びている型:", "- 新しい動物ミーム（台帳にないもの）:", "- 題材の傾向:", "- 次に試すこと:"]
(OUT / "summary.md").write_text("\n".join(md), encoding="utf-8")
print(OUT, "検索", len(rows), "本 / 上位", len(top), "/ 新しいチャンネル", len(new_ch), "/ 新しい素材", len(new_mat))
