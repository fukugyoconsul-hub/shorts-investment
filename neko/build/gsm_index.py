# greenscreenmemes.com の動物ミームの一覧を作り直す（週次）。video-sitemap1〜N から題名・mp4・掲載日を取り、題名に動物の名前があるものを research/gsm_animals.json へ
# 新しく載った素材があれば、そのあと fetch_greenscreenmemes.py → label_sheets.py → fetch_gsm_descriptions.py → autolabel_gsm.py → inspect_memes.py → catalog.py
import json, pathlib, re, time, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")
idx = get("https://greenscreenmemes.com/sitemap_index.xml")
maps = [u for u in re.findall(r"<loc>([^<]+)</loc>", idx) if "video-sitemap" in u]
AN = r"\b(cat|cats|kitten|kitty|dog|dogs|puppy|doge|shiba|monkey|ape|gorilla|hamster|goose|duck|bird|parrot|penguin|capybara|frog|raccoon|rabbit|bunny|bear|otter|seal|horse|goat|sheep|cow|pig|fox|squirrel|chihuahua|pug|corgi|husky|maxwell|floppa|chipi|banana cat|lion|tiger|panda|rat|mouse|owl|chicken|crab|fish|dolphin|deer|camel|llama|alpaca|elephant|giraffe|zebra|hippo|kangaroo|koala|sloth|lizard|snake|turtle|cockatoo|pigeon|seagull|crow|orangutan|chimp|wolf|hedgehog|ferret|guinea pig|marmot)\b"
op = ROOT / "research/gsm_animals.json"; old = {x["page"]: x for x in json.load(open(op, encoding="utf-8"))} if op.exists() else {}
out = {}
for m in maps:
    s = get(m); time.sleep(1)
    for u in re.findall(r"<url>(.*?)</url>", s, re.S):
        page = re.search(r"<loc>(.*?)</loc>", u)
        for v in re.findall(r"<video:video>(.*?)</video:video>", u, re.S):
            t = re.search(r"<video:title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</video:title>", v, re.S); c = re.search(r"<video:content_loc>(.*?)</video:content_loc>", v)
            d = re.search(r"<video:publication_date>([^<]*)", v)
            title = t.group(1).strip() if t else ""
            if page and re.search(AN, title, re.I):
                out[page.group(1)] = {"page": page.group(1), "title": title, "mp4": c.group(1) if c else None, "dur": None, "date": d.group(1)[:10] if d else None}
new = [p for p in out if p not in old]
json.dump(list(out.values()), open(op, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("動物ミーム", len(out), "本（新しく載った", len(new), "本）")
