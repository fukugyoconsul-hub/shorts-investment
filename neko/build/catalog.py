# 素材の台帳を作り直す。ラベルは assets/memes/labels.json（キー＝raw の下の「配布元/ファイル名」）、鮮度は research/freshness.json
# 感情: joy=喜び・浮かれる / smug=ドヤ・余裕・あざ笑う / shock=驚き・困惑 / anger=怒り・絶叫 / sad=悲しみ・絶望 / tired=放心・疲れ・眠い / talk=会話・説明・仕事 / misc=その他
# 鮮度: 現役=主役に使ってよい / 下火=脇役・一瞬 / 少ない=使わない / 未確認=背景・脇役だけ（判定は build/meme_freshness.py）
# ラベルのない素材は「未分類」として一覧の最後に出る → 見て labels.json に足す
import json, pathlib
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).resolve().parent.parent
info = json.load(open(ROOT / "assets/memes/_inspect.json", encoding="utf-8"))
labels = json.load(open(ROOT / "assets/memes/labels.json", encoding="utf-8"))
fp = ROOT / "research/freshness.json"; fresh = json.load(open(fp, encoding="utf-8")) if fp.exists() else {}
cat, todo = [], []
for key, x in sorted(info.items(), key=lambda kv: (not kv[0].startswith("memesstyle/"), kv[0])):
    if "error" in x: continue
    lb = labels.get(key)
    if lb and lb.get("skip"): continue
    if not lb: todo.append((key, x)); continue
    f = fresh.get(lb.get("meme"), {})
    cat.append({"file": "raw/" + key, **{k: lb.get(k) for k in ("name", "animal", "emotions", "note", "meme", "source_url", "resolution")}, **({"place": lb["place"]} if lb.get("place") else {}), **({"show": lb["show"]} if lb.get("show") else {}), **({"ng": lb["ng"]} if lb.get("ng") else {}), **({"ai": lb["ai"]} if lb.get("ai") else {}), "freshness": f.get("status", "未確認"),
                "channels180": max(f.get("n180", 0), f.get("seen180", 0)), "sec": x["sec"], "size": f"{x['w']}x{x['h']}", "audio": x["audio"], "source": key.split("/")[0], "peek": x["peek"]})
# 番号は一度付けたら変えない（台本が id で素材を指すため）。2026-12-22 素材を大きく増やしたときに、並び順で番号がずれないようにした
_old = {}
try: _old = {c["file"]: c["id"] for c in json.load(open(ROOT / "assets/memes/catalog.json", encoding="utf-8"))}
except Exception: pass
_next = max([int(v[1:]) for v in _old.values()] + [-1]) + 1
for c in cat:
    if c["file"] in _old: c["id"] = _old[c["file"]]
for c in cat:
    if "id" not in c: c["id"] = f"m{_next:03d}"; _next += 1
cat.sort(key=lambda c: c["id"])
json.dump(cat, open(ROOT / "assets/memes/catalog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
EMO = [("joy", "喜び・浮かれる"), ("smug", "ドヤ・余裕・あざ笑う"), ("shock", "驚き・困惑"), ("anger", "怒り・絶叫"), ("sad", "悲しみ・絶望"), ("tired", "放心・疲れ・眠い"), ("talk", "会話・説明・仕事"), ("misc", "その他")]
RANK = {"現役": 0, "下火": 1, "未確認": 2, "少ない": 3}
groups = [(lab, sorted([c for c in cat if k in c["emotions"]], key=lambda c: (RANK[c["freshness"]], -c["channels180"]))) for k, lab in EMO]
groups.append(("未分類（ラベルを付ける）", [{"id": "?", "name": k.split("/")[-1][:12], "peek": x["peek"], "freshness": ""} for k, x in todo]))
md = ["# 動物ミーム素材の台帳（感情ごと・鮮度順）", "", f"全{len(cat)}本（未分類 {len(todo)}本）。番号は catalog.json の id。ラベルは labels.json、鮮度は research/freshness.json。",
      "", "鮮度: 現役＝主役OK／下火＝脇役・一瞬だけ／未確認＝背景・脇役だけ／少ない＝使わない（直近180日に投稿した別々のチャンネル数で判定）", ""]
for lab, it in groups:
    md += [f"## {lab}（{len(it)}本）", ""] + [f"- {c['id']}【{c['freshness']}】{c['name']}" + (f"（{c['animal']}・{c['sec']}秒・直近180日 {c['channels180']}ch）" if c.get("animal") else "") + ({"strong": "【AIっぽい・使わない】", "mild": "【少しAIっぽい】"}.get(c.get("ai"), "")) + (f" … {c['note']}" if c.get("note") else "") + (f" ／見せ場 ss {c['show']['ss']}・{c['show']['dur']}秒（{c['show']['what']}）" if c.get("show") else "") for c in it] + [""]
(ROOT / "assets/memes/素材一覧.md").write_text("\n".join(md), encoding="utf-8")
import sys as _s; _s.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from env import FONT_LABEL
font = ImageFont.truetype(FONT_LABEL, 14); fb = ImageFont.truetype(FONT_LABEL, 22); S = 150
COL = {"現役": (0, 150, 60), "下火": (220, 120, 0), "未確認": (120, 120, 120), "少ない": (200, 0, 0), "": (0, 0, 0)}
H = sum(40 + max(1, (len(it) + 11)//12) * (S + 38) for _, it in groups)
sheet = Image.new("RGB", (12*S, H), "white"); d = ImageDraw.Draw(sheet); y = 0
for lab, it in groups:
    d.text((6, y + 6), lab, fill=(200, 0, 0), font=fb); y += 40
    for j, c in enumerate(it):
        try: im = Image.open(ROOT / "assets/memes/_peek" / c["peek"]).convert("RGB"); im.thumbnail((S - 4, S - 4))
        except Exception: continue
        X, Y = (j % 12)*S, y + (j//12)*(S + 38)
        d.text((X + 2, Y), f"{c['id']} {c['name'][:9]}", fill="black", font=font)
        if c["freshness"]: d.text((X + 2, Y + 17), f"{c['freshness']} {c.get('channels180', '')}ch", fill=COL[c["freshness"]], font=font)
        sheet.paste(im, (X + (S - im.width)//2, Y + 36))
    y += max(1, (len(it) + 11)//12) * (S + 38)
sheet.save(ROOT / "assets/memes/素材一覧_感情別.jpg", quality=82)
print(len(cat), "本を台帳に / 未分類", len(todo), "/ 鮮度", {k: sum(1 for c in cat if c["freshness"] == k) for k in RANK})
