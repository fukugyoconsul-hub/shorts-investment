# 「再利用されたコンテンツ」「量産型のコンテンツ」と見なされないための確認（2026-12-23 ユーザー「再利用コンテンツ？の対策もしておきたいね」）
# 根拠: https://support.google.com/youtube/answer/1311392 … 他の人の素材でも、独自のストーリーや解説を付けて大きく作り変えたものは可。
#       寄せ集めだけ・同じ状況で同じ結果のくり返し・各動画の違いがほとんど無いものは不可。審査はチャンネル全体（新しい動画・人気の動画・概要欄など）を見る
# 使い方: python -X utf8 build/originality.py stories/<id>.json   … make_short.py も最初に呼ぶ。問題があれば止まる（投稿済みの台本の作り直しでは注意だけ）
import itertools, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEYS = ("say", "text", "band", "line")
SIM_MAX = 0.30      # 台本の文字（3文字ずつ）の重なり。新しい話どうしは最大0.04、作り直しただけの話は0.69〜1.0だった（2026-12-23 測定）
NOTE = (40, 160)    # upload.note（概要欄のひとこと解説）の字数


def texts(o, k=""):
    if isinstance(o, dict):
        for a, b in o.items(): yield from texts(b, a)
    elif isinstance(o, list):
        for b in o: yield from texts(b, k)
    elif isinstance(o, str) and k in KEYS: yield o


def grams(story):
    t = re.sub(r"[\s。、！？!?…「」『』（）()〜~・.,♪]", "", "".join(texts(story.get("beats", []))))
    return {t[i:i + 3] for i in range(len(t) - 2)}


def load(p):
    try: return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception: return None


def check(story):
    ng, warn = [], []; sid = story.get("id"); pub = load(ROOT / "publish/published-main.json") or {}
    # 1) 話の中身が前の動画と重なっていないか（TACグループに出した001〜013も含む）
    me = grams(story)
    for p in sorted((ROOT / "stories").glob("*.json")):
        s = load(p)
        if not s or s.get("id") == sid: continue
        g = grams(s); r = len(me & g) / max(1, len(me | g))
        if r >= SIM_MAX: ng.append(f"台本の文字が {s.get('id')} と {r:.0%} 重なっています（上限{SIM_MAX:.0%}）。作り直すときも、設定・セリフ・数字・オチを新しく書く")
    # 2) ミームを流すだけの場面が無いか（どの場面にも自分たちの文字＝話がある）
    empty = [n for n, b in enumerate(story.get("beats", []), 1) if not "".join(texts(b)).strip()]
    if len(empty) > 1: ng.append(f"文字の無い場面が {len(empty)} つあります（場面 {empty}）。ミームを見せるだけの場面は1つまで")
    # 3) 続けて同じ作りにならないか（公開日時の順で、自分より前の動画と比べる）
    rec = sorted(((r.get("publishAt") or "", k) for k, r in pub.items() if not (r.get("replaced") or r.get("deletedAt"))))
    i = next((n for n, (_, k) in enumerate(rec) if k in (sid, story.get("replaces"))), len(rec))
    prev = [s for s in (load(ROOT / "stories" / f"{k}.json") for _, k in rec[:i][-7:]) if s]
    if prev:
        a = prev[-1]
        if (a.get("format"), a.get("ending")) == (story.get("format"), story.get("ending")): ng.append(f"1つ前の {a['id']} と、型（{a.get('format')}）もオチの型（{a.get('ending')}）も同じです。どちらかを変える")
        if len(prev) >= 3 and all(s.get("genre") == story.get("genre") for s in prev[-3:]): ng.append(f"ジャンル「{story.get('genre')}」が4本続きます。別のジャンルにする")
        bg = lambda s: pathlib.Path((s.get("bgm") or {}).get("file", "")).stem
        if bg(story) and bg(story) == bg(a): ng.append(f"BGMが1つ前の {a['id']} と同じ曲（{bg(a)}）です。assets/bgm/INDEX.md から別の曲を選ぶ")
        elif bg(story) and sum(bg(s) == bg(story) for s in prev) >= 2: ng.append(f"BGM {bg(story)} は直前7本で2本以上使っています。別の曲を選ぶ")
    # 4) 概要欄のひとこと解説（この話から分かるお金・心理・制度の知識）
    note = ((story.get("upload") or {}).get("note") or "").strip()
    if not NOTE[0] <= len(note) <= NOTE[1]: ng.append(f"upload.note（概要欄のひとこと解説）を{NOTE[0]}〜{NOTE[1]}字で書く（今は{len(note)}字）")
    elif any(note == ((s.get("upload") or {}).get("note") or "").strip() for s in (load(p) for p in (ROOT / "stories").glob("*.json")) if s and s.get("id") != sid): ng.append("upload.note が別の動画と同じ文です")
    if sid in pub or sid in (load(ROOT / "publish/published.json") or {}): warn, ng = ng, []  # 投稿済みの台本（TACグループの001〜013も）の書き出し直しは止めない
    return ng, warn


if __name__ == "__main__":
    bad = 0
    for f in sys.argv[1:]:
        ng, warn = check(load(f)); bad += len(ng)
        print(pathlib.Path(f).stem, "OK" if not ng and not warn else "")
        for m in ng: print("  止める:", m)
        for m in warn: print("  注意（投稿済み）:", m)
    sys.exit(1 if bad else 0)
