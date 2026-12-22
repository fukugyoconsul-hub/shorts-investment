# greenscreenmemes から集めた素材に、配布元の説明文から仮のラベルを付ける（labels.json にまだ無いものだけ）
# 2026-12-22: 素材を約900本に増やしたときに作成。仮ラベルは「auto」付き。台本に使う前に meme_sheet.py で中身（動き・声のタイミング）を見て、
#             show（見せ場の開始・長さ）と note を書き直し、auto を外す
# 鮮度: 配布元の掲載日が直近1年なら「現役」（配布元は流行った素材を載せるため）。それより前は「未確認」（週次の meme_freshness.py で確かめる）
import json, pathlib, re, datetime
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "assets/memes/raw/greenscreenmemes"
labels_p = ROOT / "assets/memes/labels.json"; labels = json.load(open(labels_p, encoding="utf-8"))
fresh_p = ROOT / "research/freshness.json"; fresh = json.load(open(fresh_p, encoding="utf-8"))
items = {re.sub(r"[^a-z0-9-]", "", x["page"].rstrip("/").split("/")[-1].lower())[:90] + ".mp4": x for x in json.load(open(ROOT / "research/gsm_animals.json", encoding="utf-8"))}
desc = json.load(open(ROOT / "research/gsm_descriptions.json", encoding="utf-8")) if (ROOT / "research/gsm_descriptions.json").exists() else {}
probe = json.load(open(ROOT / "build/_label/greenscreenmemes.json", encoding="utf-8")) if (ROOT / "build/_label/greenscreenmemes.json").exists() else {}
ANIMAL = [("猫", r"\bcats?\b|kitten|kitty|maxwell|floppa|chipi|banana cat"), ("犬", r"\bdogs?\b|pupp|doge|shiba|chihuahua|pug|corgi|husky"), ("サル", r"monkey|ape|gorilla|orangutan|chimp"),
          ("ハムスター", r"hamster"), ("カピバラ", r"capybara"), ("鳥", r"goose|duck|bird|parrot|penguin|owl|chicken|pigeon|seagull|crow|cockatoo"), ("クマ", r"\bbear"), ("カエル", r"frog"),
          ("アライグマ", r"raccoon"), ("ウサギ", r"rabbit|bunny"), ("その他の動物", r".")]
EMO = [("joy", r"danc|happy|celebrat|party|jump|excit|vibing|vibe|groov|wiggle|spin|cheer|clap|yay|fun\b|smil|twerk|singing|sings"),
       ("smug", r"money|cash|rich|flex|cool|sunglass|smirk|laugh|confiden|chill|boss|sigma|proud|swag|counting|wealth|mock|evil"),
       ("shock", r"shock|surpris|stun|scared|confus|what\b|huh|stare|staring|wide.eye|jaw|gasp|freez|disbelief|horrif|panic|awkward|side.eye"),
       ("anger", r"angry|mad\b|scream|yell|attack|hit|slap|punch|fight|rage|hiss|furious|shout|bark|annoy|frustrat"),
       ("sad", r"\bsad|cry|crying|tear|depress|sob|lonely|beg|broke|heartbr|disappoint|upset|whimper"),
       ("tired", r"sleep|tired|yawn|lazy|bored|exhaust|nap|faint|dead|dizzy|drunk|overwork|more work"),
       ("talk", r"talk|says|saying|speak|meow|explain|chat|conversation|repl|answer|asks|asking|telling|tell\b|calls|phone")]
cut = (datetime.date.today() - datetime.timedelta(days=365)).isoformat()
added = skipped = 0
for p in sorted(RAW.glob("*.mp4")):
    key = f"greenscreenmemes/{p.name}"
    if key in labels and not labels[key].get("auto"): continue  # 手で直したラベル（auto なし）は触らない。auto のものは説明文が増えたら作り直す
    x = items.get(p.name)
    if not x: continue
    d = desc.get(x["page"], {}); pr = probe.get(p.name, {})
    text = f"{x['title']} {d.get('desc', '')}".lower()
    name = re.sub(r"\s*(meme)?\s*green screen.*$", "", x["title"], flags=re.I).strip() or x["title"]
    animal = next(a for a, r in ANIMAL if re.search(r, x["title"].lower()) or (a == "その他の動物"))
    emo = [e for e, r in EMO if re.search(r, x["title"].lower())] or [e for e, r in EMO if re.search(r, text)][:2] or ["misc"]
    lb = {"name": name, "animal": animal, "emotions": emo[:3], "auto": True, "meme": p.stem, "source_url": x["page"],
          "resolution": f"{pr.get('w')}x{pr.get('h')}" if pr else None, "site_date": x.get("date"),
          "note": ("配布元の説明: " + d["desc"][:300]) if d.get("desc") else "配布元の説明なし（題名から仮に分類）",
          "show": {"ss": 0, "dur": round(min(5.0, max(3.0, float(pr.get("sec") or 5))), 1), "what": "仮（未確認）。使う前に meme_sheet.py で見せ場を見る"}}
    sk = []
    if pr.get("green") is not None and pr["green"] < 0.25: sk.append(f"背景が緑ではない（緑の割合 {pr['green']}）")
    if pr.get("w") and min(pr["w"], pr["h"]) < 480: sk.append(f"画質が低い（{pr['w']}x{pr['h']}）")
    if pr.get("sec") and pr["sec"] > 120: sk.append(f"長すぎる（{pr['sec']}秒）")
    if sk: lb["skip"] = "／".join(sk); skipped += 1
    # AIで作ったような見た目の素材は使わない（2026-12-22 ユーザー）。前に付けた印（ai・ng・place）は引き継ぎ、新しい素材は説明文から仮に付ける（label_sheets で目で見て直す）
    lb.update({k: labels[key][k] for k in ("ai", "ng", "place") if labels.get(key, {}).get(k)})
    if key not in labels and re.search(r"ai[- ]generated|ai[- ]animated|\bai (?:animal|video|cat|edit)|3d[- ]animat|viral 3d|\bcgi\b", text): lb["ai"] = "strong"
    labels[key] = lb; added += 1
    if (x.get("date") or "") >= cut and p.stem not in fresh:
        fresh[p.stem] = {"checked": datetime.date.today().isoformat(), "status": "現役", "basis": f"greenscreenmemes 掲載 {x['date']}（直近1年に配布元が載せた＝流行った素材）", "n180": 0}
json.dump(labels, open(labels_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(fresh, open(fresh_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("仮ラベル", added, "本（使えないもの", skipped, "本）")
