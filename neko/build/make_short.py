# 動物ミームのショートを台本（stories/<id>.json）から作る。ナレーションなし：ミームの映像と音＋文字＋BGM。画面の型は layout（simple＝上位の猫ミームの型・既定／classic＝12/17までの型）
# 使い方: python -X utf8 build/make_short.py stories/001_kyuryobi.json [--snap]
#   → renders/<id>.mp4（1080x1920・30fps）、--snap で build/<id>/snap.jpg（確認用のコマ一覧）
# 仕組み: 場面（beat）ごとに ffmpeg で1本ずつ作り（背景の写真 → 緑を抜いたミーム → 文字の画像）、つないでから BGM を足す
#   ミームの緑の色と、動物の写っている範囲は素材ごとに自動で測る（緑の濃さが素材ごとに違うため）
#   音: ミームの音は1つずつ -16 LUFS にそろえる。BGM は台本の bgm.beats の場面だけ一定の音量で鳴らす（曲入りのミームと重ねない）。最後に全体を -14 LUFS
import json, sys, subprocess, shutil, pathlib, re, math, statistics as st
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from env import FF, FFPROBE, FONT_BOLD, FONT_LABEL
from textfx import solid_text, solid_center  # 太いふちの文字は、閉じた穴（8・年・円の中）をふちの色で埋める
W, H, FPS = 1080, 1920, 30
HEADER = 300
FONT = FONT_BOLD   # クラウド: Noto Sans CJK JP Black／手元: HG創英角ゴシックUB（build/env.py）
def font(size): return ImageFont.truetype(FONT, size)

story_path = pathlib.Path(sys.argv[1]); story = json.load(open(story_path, encoding="utf-8"))
# 2026-12-20 ユーザー指示: 同じミームを1本の中で2回以上使わない・ミームを細切れにしない
_ids = [i for _b in story.get("beats", []) for i in dict.fromkeys(a.get("id") for a in _b.get("actors", []) if a.get("id"))]  # 1つの場面で同じ素材を左右に分けて置く（会話する2匹の猫 m040）のは1回と数える
# お気に入り（assets/memes/favorites.json。2026-12-22 ユーザー「このミーム好きなんだよね。頻度高めで」）: 同じグループの素材（会話する猫の m040・m705 など）は同じミームとして数える
_FAV = json.load(open(ROOT / "assets/memes/favorites.json", encoding="utf-8")) if (ROOT / "assets/memes/favorites.json").exists() else {"groups": {}}
_FAVOF = {i: g for g, v in _FAV.get("groups", {}).items() for i in v.get("ids", [])}
def _key(i): return "fav:" + _FAVOF[i] if i in _FAVOF else i
_ids = [k for _b in story.get("beats", []) for k in dict.fromkeys(_key(a.get("id")) for a in _b.get("actors", []) if a.get("id"))]
_dup = sorted({i for i in _ids if _ids.count(i) > 1})
if _dup: sys.exit(f"止めました: 同じミームを2回以上使っています（{', '.join(_dup)}）。1本の中では1回まで")
# 再利用・量産型コンテンツ対策（2026-12-23 ユーザー指示。build/originality.py）。stories/ の台本だけ確かめる（試作は対象外）
if story_path.resolve().parent == ROOT / "stories":
    import originality; _ng, _warn = originality.check(story)
    for _m in _warn: print("注意（投稿済みの作り直し）:", _m)
    if _ng: sys.exit("止めました（オリジナル性の確認）:\n  " + "\n  ".join(_ng))
# 2026-12-22 ユーザー「なんか同じ素材ばかりな気がする。使い回しはしてもいいんだけど、もっと他にもたくさんの素材があったでしょ？」
# （8本で「は？」の猫・泣くバナナ猫が8本とも出ていた）→ 直前の7本（publish/published-main.json の公開日時の順）のうち2本以上で使ったミームは止める
def _recent_memes():
    import json as _j
    pp = ROOT / "publish/published-main.json"
    if not pp.exists(): return []
    # 差し替えた旧版（replaced・deletedAt）は公開されないので数えない（2026-12-22、削除済みの旧版で止まった）
    rec = sorted(((r.get("publishAt") or "", k, r) for k, r in _j.load(open(pp, encoding="utf-8")).items() if not (r.get("replaced") or r.get("deletedAt"))), key=lambda x: x[0])
    me = next((i for i, (_, k, _r) in enumerate(rec) if k == story.get("id") or k == story.get("replaces")), None)
    prev = rec[:me][-7:] if me is not None else rec[-7:]
    out = []
    for _, k, r in prev:
        ms = r.get("memes")
        if not ms:
            sp = ROOT / "stories" / f"{k}.json"
            ms = [x.get("id") for b in (_j.load(open(sp, encoding="utf-8")).get("beats", []) if sp.exists() else []) for x in b.get("actors", [])]
        out.append((k, set(_key(m) for m in ms if m)))
    return out
_rc = _recent_memes()
_over = sorted({i for i in set(_ids) if sum(i in ms for _, ms in _rc) >= (int(_FAV.get("max_in_recent7", 4)) if i.startswith("fav:") else 2)})  # お気に入りは直前7本のうち4本まで
if not any(i.startswith("fav:") for i in _ids) and _FAVOF: print("注意: お気に入りのミーム（" + "・".join(v["name"] for v in _FAV["groups"].values() if v.get("ids")) + "）が入っていない。気持ちが合う場面があれば入れる（assets/memes/favorites.json）")
if _over and "--allow-reuse" not in sys.argv:
    sys.exit("止めました: 直前の7本のうち2本以上で使ったミームがあります（" + ", ".join(f"{i}: " + "・".join(k for k, ms in _rc if i in ms) for i in _over) + "）。まだ使っていない素材から、場面の気持ち・声に合うものを選ぶ")
# 素材の音だけ別の曲に差し替える（actor の "sound"）。曲の一覧と使い方は assets/memes/sounds.json（2026-12-23 ユーザー「たまにネタとして挿げ替えてもおもしろい」）。たまにのネタなので、直前7本で使っていたら止める
_SND = json.load(open(ROOT / "assets/memes/sounds.json", encoding="utf-8"))["sounds"] if (ROOT / "assets/memes/sounds.json").exists() else {}
for _b in story.get("beats", []):
    for _a in _b.get("actors", []):
        if not _a.get("sound"): continue
        if _a["sound"] not in _SND: sys.exit(f"止めました: 差し替えの曲 {_a['sound']} は assets/memes/sounds.json にありません")
        if _a.get("id") not in _SND[_a["sound"]]["for"]: sys.exit(f"止めました: {_a['sound']} は {'・'.join(_SND[_a['sound']]['for'])} 用の曲です（踊りの拍に合わせて切り出してあるため）")
        _pv = [k for k, _ in _rc if (ROOT / "stories" / f"{k}.json").exists() and f'"sound": "{_a["sound"]}"' in (ROOT / "stories" / f"{k}.json").read_text(encoding="utf-8")]
        if _pv: sys.exit(f"止めました: 差し替えの曲 {_a['sound']} は直前7本の {'・'.join(_pv)} で使っています（たまに使うネタ）。元の音で使う")
for _n, _b in enumerate(story.get("beats", []), 1):
    if _b.get("actors") and float(_b.get("dur", 0)) < 3.0: print(f"注意: 場面{_n} が {_b.get('dur')}秒と短い（ミームを細切れにしない。見せ場をフルで、目安3秒以上）")
# 尺は40秒〜1分くらい（2026-12-23 ユーザー「40秒～1分程度の間で作成することを心掛けてほしい」）
_len = sum(float(_b.get("dur", 0)) for _b in story.get("beats", []))
if "--any-length" not in sys.argv:
    if _len < 40: sys.exit(f"止めました: 全体が {_len:.1f}秒です。40秒〜1分くらいにする（場面を足す。1場面を引きのばすだけにしない）")
    if _len > 65: sys.exit(f"止めました: 全体が {_len:.1f}秒です。40秒〜1分くらいにする（要らない場面を外す）")
if _len > 60: print(f"注意: 全体が {_len:.1f}秒。1分くらいまでに収める")
SID = story["id"]; WORK = ROOT / "build" / SID; WORK.mkdir(parents=True, exist_ok=True); (ROOT / "renders").mkdir(exist_ok=True)
MAXB = story.get("max_balance", 1)
METER = story.get("meter_label", "残高"); UNIT = story.get("unit", "円")
# 画面の型。simple＝再生数上位の猫ミーム（ほのぼの猫ミームなど）の型：全面の写真＋黒帯の題名＋赤い小箱＋縁取りの文字＋白いふちのミーム（2026-12-18、ユーザー「枠が多すぎて観づらい」）
#           classic＝12/17までの型（上の黒い見出し・残高メーター・増減の箱・緑の吹き出し）。投稿済み・予約済みの台本だけに使う
LAYOUT = story.get("layout", "simple")
BAND = (190, 430)   # simple: 題名の黒帯の上と下（上位の動画を測った位置。上の190pxは写真が見える）
CHIP_Y = 470        # simple: 赤い小箱（段階・金額・時刻）の上
# 上の黒帯に出す文字。場面に "band": [1行目, 2行目] があればそれを出し、次に band のある場面まで残す（無ければ題名）。
# 問題・クイズ・二択・心理実験は、ここに問題文を出して答え・種明かしまで残す（2026-12-19 ユーザー「なるべく後ろまで問い文を残しておくべき。
# タイトルテロップは動画タイトルにするだけで、タイトルテロップだった部分は問題文にする」）。色は "band_colors"（無ければ題名と同じ赤・黄）
_band, _bcol = None, None
for _b in story.get("beats", []):
    if _b.get("band"): _band, _bcol = _b["band"], _b.get("band_colors")
    _b["_band"], _b["_band_colors"] = _band, _bcol
OUTLINE = 9         # simple: ミームの白いふち（px）
import unicodedata
_CAT = json.load(open(ROOT / "assets/memes/catalog.json", encoding="utf-8"))
_CAT = _CAT["items"] if isinstance(_CAT, dict) else _CAT
_NORM = {unicodedata.normalize("NFKC", p.relative_to(ROOT / "assets/memes/raw").as_posix()).replace(" ", "").lower(): p.relative_to(ROOT / "assets/memes/raw").as_posix()
         for p in (ROOT / "assets/memes/raw").glob("*/*") if p.suffix.lower() in (".mp4", ".mov", ".webm")}
def resolve(a):
    """actor の file を実在のファイル名にそろえる（id 指定・全角半角や空白の違いを吸収）"""
    if a.get("id") and not a.get("file"):
        it = next((c for c in _CAT if c["id"] == a["id"]), None)
        if not it: raise SystemExit(f"素材 id が見つかりません: {a['id']}")
        if it.get("ng"): raise SystemExit(f"止めました: {a['id']}（{it.get('name')}）は使わない素材です: {it['ng']}")  # 映ってはいけない物がある素材（labels.json の ng。2026-12-22）
        a["file"] = it["file"].removeprefix("raw/")
        for k, v in (it.get("place") or {}).items(): a.setdefault(k, v)  # 素材ごとの置き方（切り口の向きなど。catalog の place）
        if a.get("min_ss"): a["ss"] = max(a.get("ss", 0), a["min_ss"])  # 頭に配布元のタイトルなどが映る素材は、その後の秒から使う（叫ぶ鳥 m727 の最初の2コマ。2026-12-22）
    f = a["file"].removeprefix("raw/")
    if not (ROOT / "assets/memes/raw" / f).exists():  # 2026-12-22: greenscreenmemes の素材はリポジトリに入れず、要る分だけ配布元から取る
        _sj = ROOT / "assets/memes/raw" / f.split("/")[0] / "_source.json"
        _u = (json.load(open(_sj, encoding="utf-8")).get("files", {}).get(f.split("/")[-1], "") if _sj.exists() else "")
        if " | " in _u:
            import urllib.request
            (ROOT / "assets/memes/raw" / f).write_bytes(urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(_u.split(" | ")[1], safe=":/%?=&"), headers={"User-Agent": "Mozilla/5.0"}), timeout=90).read())
            print("  素材を配布元から取得:", f)
    if not (ROOT / "assets/memes/raw" / f).exists():
        k = unicodedata.normalize("NFKC", f).replace(" ", "").lower()
        if k not in _NORM: raise SystemExit(f"素材ファイルが見つかりません: {f}")
        f = _NORM[k]
    a["file"] = f
# AIで作ったような見た目の素材は使わない（2026-12-22 ユーザー「デザインがAI感満載の素材はなるべく使わない方向性で」）。labels.json の ai: strong＝止める／mild（少しAIっぽい加工）＝1本に2つまで
# どうしても要るときだけ、台本に "allow_ai": {"m000": "使う理由"} を書く
_AI = {c["id"]: c for c in _CAT if c.get("ai")}
_used = {a.get("id") for _b in story["beats"] for a in _b["actors"]} | {(story.get("thumb", {}).get("actor") or {}).get("id")}
_strong = sorted(i for i in _used if i in _AI and _AI[i]["ai"] == "strong" and i not in story.get("allow_ai", {}))
if _strong: sys.exit("止めました: AIで作ったような見た目の素材です（" + ", ".join(f"{i} {_AI[i]['name'][:14]}" for i in _strong) + "）。実写の動物の素材に替える")
_mild = sorted(i for i in _used if i in _AI and _AI[i]["ai"] == "mild")
if len(_mild) > 2: print("注意: 少しAIっぽい素材が " + str(len(_mild)) + "つ（" + ", ".join(_mild) + "）。1本に2つまでにする")
for _b in story["beats"]:
    for _a in _b["actors"]: resolve(_a)
if story.get("thumb", {}).get("actor"): resolve(story["thumb"]["actor"])
# 音が途中から始まる場面を止める（2026-12-23 ユーザー「ここの音源が途中から始まっている感じで少し変」。021 の Happy Cat が歌の1.2秒目から鳴っていた）
#   直し方: ①口の動きと音が合う素材（鳴く・話す）は ss を候補の秒にずらす ②曲や環境音は、絵の ss はそのままで "snd_ss": 秒 を書き、音だけ頭から流す
#           ③切れ目の無い音（いびき・ざわめき）は "snd_fade": 0.3 でゆっくり入れる ④聞いても自然だと分かっているときだけ "mid_ok": "理由"
import audio_heads as _ah
_mid = []
for _n, _b in enumerate(story["beats"], 1):
    for _a in _b["actors"]:
        if _a.get("mute") or _a.get("sound") or _a.get("snd_fade") or _a.get("mid_ok"): continue
        _s = float(_a.get("snd_ss", _a.get("ss", 0)))
        _m, _c = _ah.check(ROOT / "assets/memes/raw" / _a["file"], _s)
        if _m: _mid.append(f"  場面{_n} {_a.get('id')}: {_s}秒は音の途中。近くの音の頭: {'・'.join(map(str, _c))}")
if _mid: sys.exit("止めました: ミームの音が途中から始まる場面があります\n" + "\n".join(_mid) + "\n  鳴く・話す素材は ss をその秒に、曲や環境音は \"snd_ss\" に書いて音だけ頭から流す（build/audio_heads.py で波形を見られる）")

def run(args, **kw):
    r = subprocess.run([FF, "-hide_banner", "-v", "error", "-y"] + args, capture_output=True, text=True, encoding="utf-8", errors="ignore", **kw)
    if r.returncode: raise SystemExit("ffmpeg 失敗:\n" + r.stderr[-3000:])
    return r

def loudness(args):
    """integrated loudness (LUFS) of the given input args"""
    r = subprocess.run([FF, "-hide_banner", "-nostats"] + args + ["-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else None

# ---------- ミームの緑と写っている範囲を測る ----------
import time; RUN_STAMP = time.strftime("%Y%m%d_%H%M%S")
PROBE_N = 0  # 確認用のコマは毎回別の名前で書く（同じ名前だと、書けなかったときに前のコマを読んでしまう）
def analyze(file, ss, dur, region=None):
    src = str(ROOT / "assets/memes/raw" / file)
    clip = float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True).stdout.strip() or 0)
    span = max(min(ss + dur, clip - 0.1) - ss - 0.05, 0.1)  # 素材の長さを超えて測らない（超えると前のコマを読んでしまう）
    global PROBE_N
    frames = []
    for k in range(12):  # 12コマの和集合（動き回る素材の手足が切れないように）
        PROBE_N += 1; o = WORK / "_probe" / RUN_STAMP / f"{PROBE_N:04d}.png"; o.parent.mkdir(parents=True, exist_ok=True)
        run(["-ss", f"{ss + 0.05 + k * span / 12:.2f}", "-i", src, "-frames:v", "1", str(o)])
        if o.exists(): frames.append(np.asarray(Image.open(o).convert("RGB")).astype(int))
    h, w, _ = frames[0].shape
    ring = np.concatenate([np.concatenate([f[:6].reshape(-1, 3), f[-6:].reshape(-1, 3), f[:, :6].reshape(-1, 3), f[:, -6:].reshape(-1, 3)]) for f in frames])
    greenish = ring[(ring[:, 1] > ring[:, 0] + 50) & (ring[:, 1] > ring[:, 2] + 30)]
    key = np.median(greenish if len(greenish) > 100 else ring, axis=0).astype(int)
    fg = np.zeros((h, w), bool)
    for f in frames:
        d = np.abs(f - key).sum(axis=2)
        gr = (f[:, :, 1] > f[:, :, 0] + 40) & (f[:, :, 1] > f[:, :, 2] + 25)
        dark = f.sum(axis=2) < 40  # 素材の頭の黒いコマ
        fg |= (d > 120) & ~gr & ~dark
    # 12コマだけだと、一定の速さで揺れる素材のいちばん端のコマを取りこぼして頭が切れる（マックスウェル m542 の横揺れ。2026-12-22）→ 毎秒15コマを小さくして全部見る
    sw = 480; sh = max(int(h * sw / w) // 2 * 2, 2)
    raw = subprocess.run([FF, "-v", "error", "-ss", f"{ss:.2f}", "-t", f"{span + 0.05:.2f}", "-i", src, "-vf", f"fps=15,scale={sw}:{sh}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    if len(raw) >= sw * sh * 3:
        q = np.frombuffer(raw, np.uint8)[: len(raw) // (sw * sh * 3) * sw * sh * 3].reshape(-1, sh, sw, 3).astype(int)
        r_, g_, b_ = q[..., 0], q[..., 1], q[..., 2]
        big = ((np.abs(q - key).sum(axis=3) > 120) & ~((g_ > r_ + 40) & (g_ > b_ + 25)) & ~(q.sum(axis=3) < 40)).any(axis=0)
        fg |= np.asarray(Image.fromarray(big.astype(np.uint8) * 255).resize((w, h), Image.NEAREST)) > 0
    if region:  # 素材の横の一部だけ使う（[左の割合, 右の割合]）。2匹が両端にいる素材から1匹だけ切り出す（しゃべる2匹の猫 m040 の右＝会話の相手。2026-12-19）
        fg[:, :int(region[0] * w)] = False; fg[:, int(region[1] * w):] = False
    rows = np.where(fg.sum(axis=1) > w * 0.01)[0]; cols = np.where(fg.sum(axis=0) > h * 0.01)[0]
    if len(rows) == 0: rows, cols = np.arange(h), np.arange(w)
    m = 24
    x0, x1 = max(cols[0] - m, 0), min(cols[-1] + m, w - 1); y0, y1 = max(rows[0] - m, 0), min(rows[-1] + m, h - 1)
    if region:  # 余白（m）で region の外まで切り出さない（会話する猫 m705 で、隣の猫の切り口の線が細い筋で映った。2026-12-22）
        x0, x1 = max(x0, int(region[0] * w)), min(x1, int(region[1] * w) - 1)
    return {"key": "0x%02X%02X%02X" % tuple(key), "box": [int(x0), int(y0), int(x1 - x0 + 1) // 2 * 2, int(y1 - y0 + 1) // 2 * 2], "src_wh": [w, h], "touch_bottom": bool(y1 >= h - 12), "clip": clip,
            # 体が下でまっすぐ切れている素材: 切り口の下に残る緑の余白（素材のpx）。この分だけ画面の外へ下げて、切り口と白いふちを見せない（2026-12-23）
            "gap": int(y1 - rows[-1]), "cut": bool(rows[-1] >= h - 16 and fg[max(rows[-1] - 6, 0):rows[-1] + 1].any(axis=0).sum() > w * 0.25)}

# ---------- 画像（見出し・背景・文字） ----------
def rounded(d, box, r, fill, outline=None, width=0): d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)

def text_w(f, s): return f.getbbox(s)[2] - f.getbbox(s)[0]

def money(v):
    """450000 → 45万円、88000 → 88,000円（小数の「8.8万」は字の間が空いて読みにくいので使わない）"""
    a = abs(v)
    return (f"{a // 10000:,}万" if a >= 10000 and a % 10000 == 0 else f"{a:,}") + UNIT

def draw_center(d, cx, cy, s, f, **kw):
    """文字の見た目の箱（getbbox）の中心を (cx, cy) にそろえて描く"""
    bb = f.getbbox(s); d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), s, font=f, **kw)

def base_image_simple(beat):
    bg = Image.open(ROOT / "assets/bg" / (beat["bg"] + ".png")).convert("RGB")
    sc = max(W / bg.width, H / bg.height); bg = bg.resize((round(bg.width * sc), round(bg.height * sc)), Image.LANCZOS)
    x, y = (bg.width - W) // 2, (bg.height - H) // 2; img = bg.crop((x, y, x + W, y + H))
    if beat.get("tint"):
        r, g, b, a = beat["tint"]; img = Image.blend(img, Image.new("RGB", img.size, (r, g, b)), a)
    if beat.get("burst"):  # 集中線（驚き・山場の場面だけ）。上位の動画の「0円」「喜びの舞」などの場面と同じ使い方
        col = {"yellow": (255, 214, 0, 150), "red": (255, 40, 40, 120)}.get(beat["burst"], (255, 255, 255, 150))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov); cx, cy, n = W / 2, 1150, 40
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 0.45) / n
            od.polygon([(cx, cy), (cx + 3000 * math.cos(a0), cy + 3000 * math.sin(a0)), (cx + 3000 * math.cos(a1), cy + 3000 * math.sin(a1))], fill=col)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(img)
    d.rectangle((0, BAND[0], W, BAND[1]), fill="black")
    lines = beat.get("_band") or story["title"]
    cols = (beat.get("_band_colors") if beat.get("_band") else None) or story.get("title_colors", ["#ff2a2a", "#ffe600"])
    pitch = (BAND[1] - BAND[0]) / len(lines)
    size = 104 if len(lines) > 1 else 124
    while max(text_w(font(size), l) for l in lines) > W - 70: size -= 2   # 2行とも同じ大きさ（長いほうに合わせる）
    for i, l in enumerate(lines):
        draw_center(d, W / 2, BAND[0] + pitch * (i + 0.5), l, font(size), fill=cols[i % len(cols)])
    return img

def pop_image(text, color="red"):
    """大きな縁取り文字（驚き・金額の増減）。箱は付けない"""
    fill = {"red": "#ff2020", "green": "#19d35a", "yellow": "#ffe600", "blue": "#2b6fff"}.get(color, color)
    fs = font(132); lines = text.split("\n")
    while max(text_w(fs, l) for l in lines) > W - 140: fs = font(fs.size - 4)
    pitch = int(fs.size * 1.1); im = Image.new("RGBA", (W, pitch * len(lines) + 80), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for k, l in enumerate(lines):
        solid_center(im, W / 2, 40 + pitch * (k + 0.5), l, fs, fill, [(22, "black"), (12, "white")])
    return im.rotate(6, expand=True, resample=Image.BICUBIC)

def ui_image_simple(beat, ph, placed):
    """simple の文字の画像と、文字のいちばん下の y を返す（ミームはこの下から置く）"""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img); bottom = BAND[1] + 20
    tag = ph.get("tag", beat.get("tag"))
    if tag:  # 赤い小箱（段階・金額・時刻）。黒い字に白いふち
        f = font(90); bb = f.getbbox(tag); bw, bh = bb[2] - bb[0] + 64, 124; x0 = (W - bw) // 2
        d.rectangle((x0, CHIP_Y, x0 + bw, CHIP_Y + bh), fill="#e8141c")
        draw_center(d, W / 2, CHIP_Y + bh / 2, tag, f, fill="black", stroke_width=6, stroke_fill="white")
        bottom = CHIP_Y + bh
    if ph.get("say"):  # セリフ：白い字に黒いふち。箱は付けない
        lines = ph["say"].split("\n"); fs = font(88)
        while max(text_w(fs, l) for l in lines) > W - 110: fs = font(fs.size - 3)
        pitch = int(fs.size * 1.17); top = bottom + 22; al = ph.get("say_align", "center")
        for k, l in enumerate(lines):
            bb = fs.getbbox(l); tw = bb[2] - bb[0]
            x = {"left": 50, "right": W - 50 - tw}.get(al, (W - tw) / 2) - bb[0]
            solid_text(img, (x, top + pitch * k - bb[1] + 11), l, fs, "white", [(11, "black")])
        bottom = top + pitch * (len(lines) - 1) + fs.size + 22
    pop = ph.get("pop")
    if not pop and ph.get("delta"):  # 12/17までの台本の「増えた・減ったお金」は大きな縁取り文字にする
        pop = {"text": "\n".join(f"{n} {'+' if v > 0 else '−'}{money(v)}" for n, v in ph["delta"]), "color": "green" if ph["delta"][-1][1] > 0 else "red"}
    if pop:  # セリフのすぐ下に置き、ミームはその下から（ミームの顔に文字をかぶせない）
        pi = pop_image(pop["text"], pop.get("color", "red")); pi = pi.crop(pi.getbbox())
        py = int(pop.get("y", bottom + 6)); img.alpha_composite(pi, ((W - pi.width) // 2, py)); bottom = max(bottom, py + pi.height - 20)
    for a, p in placed:  # 名前：縁取りの文字だけ（ミームの下のほう。ショートの下の文字にかからない高さまで）
        if not a.get("label") or a.get("at", 0) > ph["t"] + 1e-6: continue
        fl = font(94); t = a["label"]; tw = text_w(fl, t)
        col = {"red": "#e8141c", "blue": "#1f5fd6"}.get(a.get("label_color"), "black")
        cx = min(max(p["x"] + p["w"] / 2, tw / 2 + 34), W - tw / 2 - 34); cy = max(min(p["y"] + p["h"] * 0.82, H - 340), bottom + 70)
        solid_center(img, cx, cy, t, fl, col, [(13, "white")])
    return img, bottom

def base_image(beat):
    if LAYOUT == "simple": return base_image_simple(beat)
    img = Image.new("RGB", (W, H), "black")
    bg = Image.open(ROOT / "assets/bg" / (beat["bg"] + ".png")).convert("RGB")
    sc = max(W / bg.width, (H - HEADER) / bg.height); bg = bg.resize((round(bg.width * sc), round(bg.height * sc)), Image.LANCZOS)
    x = (bg.width - W) // 2; bg = bg.crop((x, 0, x + W, H - HEADER))
    if beat.get("tint"):
        r, g, b, a = beat["tint"]; bg = Image.blend(bg, Image.new("RGB", bg.size, (r, g, b)), a)
    img.paste(bg, (0, HEADER))
    d = ImageDraw.Draw(img)
    for i, (line, col) in enumerate(zip(story["title"], ["white", "#ffe100"])):
        size = 82
        while text_w(font(size), line) > W - 50: size -= 2
        f = font(size); tw = text_w(f, line)
        d.text(((W - tw) // 2, 52 + i * 112), line, font=f, fill=col, stroke_width=4, stroke_fill="#b00000" if i else "black")
    return img

def meter_color(r): return "#18a34a" if r > 0.5 else ("#f08c00" if r > 0.15 else "#e01e1e")

BUBBLES = {}  # 段階ごとの吹き出しの枠（behind_bubble の置き方で使う）

def ui_image(beat, ph, placed):
    """文字の画像と、文字のいちばん下の y を返す"""
    if LAYOUT == "simple": return ui_image_simple(beat, ph, placed)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img); bottom = 640
    # 段階タグ
    if beat.get("tag"):
        f = font(64); tw = text_w(f, beat["tag"])
        rounded(d, (36, 326, 36 + tw + 56, 426), 18, "#e01e1e", "white", 5)
        d.text((64, 340), beat["tag"], font=f, fill="white")
    # 残高と色のメーター（数字の話だけ）
    y = 446
    if ph.get("balance") is not None:
        bal = ph["balance"]; ratio = max(min(bal / MAXB, 1), 0)
        rounded(d, (36, 446, W - 36, 640), 26, "white", "black", 6)
        d.text((70, 500), METER, font=font(56), fill="black")
        s = f"{bal:,}{UNIT}"; fn = font(110)
        while text_w(fn, s) > W - 140 - text_w(font(56), METER) - 40: fn = font(fn.size - 4)
        d.text((W - 70 - text_w(fn, s), 462 + (110 - fn.size) // 2), s, font=fn, fill=meter_color(ratio), stroke_width=2, stroke_fill="black")
        rounded(d, (70, 594, W - 70, 624), 15, "#dddddd")
        if ratio > 0: rounded(d, (70, 594, 70 + max(int((W - 140) * ratio), 30), 624), 15, meter_color(ratio))
        y = 660
    # 増えた・減ったお金
    if ph.get("delta"):
        fl = font(58); lines = [(n, v) for n, v in ph["delta"]]
        bh = 22 + 74 * len(lines)
        rounded(d, (36, y, W - 36, y + bh), 20, (0, 0, 0, 170))
        for k, (n, v) in enumerate(lines):
            amt = ("+" if v > 0 else "−") + f"{abs(v):,}{UNIT}"
            d.text((66, y + 14 + 74 * k), n, font=fl, fill="white")
            d.text((W - 66 - text_w(fl, amt), y + 14 + 74 * k), amt, font=fl, fill="#3dff7a" if v > 0 else "#ff3b3b", stroke_width=3, stroke_fill="black")
        y += bh + 22; bottom = y
    # 吹き出し（白地に緑の枠）
    if ph.get("say"):
        fs = font(72); lines = ph["say"].split("\n")
        while max(text_w(fs, l) for l in lines) > W - 160: fs = font(fs.size - 3)
        bw = max(text_w(fs, l) for l in lines) + 100; bh = 44 + int(fs.size * 1.22) * len(lines)
        x0 = (W - bw) // 2; y0 = max(y, (800 if ph.get("balance") is not None else 560) if not ph.get("delta") else y)
        rounded(d, (x0, y0, x0 + bw, y0 + bh), 38, "white", "#21b04b", 12); BUBBLES[id(ph)] = (x0, y0, x0 + bw, y0 + bh)
        for k, l in enumerate(lines):
            d.text(((W - text_w(fs, l)) // 2, y0 + 24 + int(fs.size * 1.22) * k), l, font=fs, fill="black")
        if ph.get("sayer"):
            fsy = font(46); t = ph["sayer"]; tw = text_w(fsy, t)
            rounded(d, (x0 - 6, y0 - 44, x0 + tw + 34, y0 + 14), 12, "#e01e1e", "white", 4); d.text((x0 + 14, y0 - 38), t, font=fsy, fill="white")
        bottom = y0 + bh
    # 名前のラベル（出ているミームだけ）
    for a, p in placed:
        if not a.get("label") or a.get("at", 0) > ph["t"] + 1e-6: continue
        fl = font(54); t = a["label"]; tw = text_w(fl, t)
        col = "#e01e1e" if a.get("label_color") == "red" else "#1f5fd6"
        lx = min(max(p["x"] + p["w"] * 0.80 - tw / 2, 20), W - tw - 70); ly = max(p["y"] + 8, bottom + 12)
        rounded(d, (lx, ly, lx + tw + 44, ly + 78), 14, col, "white", 5); d.text((lx + 22, ly + 10), t, font=fl, fill="white")
    return img, bottom

def stamp_image(text):
    if LAYOUT == "simple": return pop_image(text, "red")
    fs = font(112); tw = text_w(fs, text)
    im = Image.new("RGBA", (tw + 120, 230), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    rounded(d, (10, 10, tw + 110, 220), 30, "#e01e1e", "white", 12)
    d.text((60, 46), text, font=fs, fill="white", stroke_width=4, stroke_fill="#600000")
    return im.rotate(-7, expand=True, resample=Image.BICUBIC)

def line_image(text, color="white"):
    """actor の line（ミームの真上に付いて一緒に動くセリフ）。白い字に黒いふち"""
    lines = text.split("\n"); fs = font(88)
    while max(text_w(fs, l) for l in lines) > W - 110: fs = font(fs.size - 3)
    pitch = int(fs.size * 1.17); tw = max(text_w(fs, l) for l in lines)
    im = Image.new("RGBA", (tw + 60, pitch * len(lines) + 50), (0, 0, 0, 0))
    for k, l in enumerate(lines):
        bb = fs.getbbox(l); solid_text(im, ((im.width - (bb[2] - bb[0])) / 2 - bb[0], 20 + pitch * k - bb[1] + 5), l, fs, color, [(11, "black")])
    return im

# ---------- 場面を1本ずつ作る ----------
# 2026-12-23 追加（ユーザーの参考動画 FiCNGvjikl8・ZF1V-yYJoms の見せ方）。どれも actor に書く:
#   "out": 秒     … その秒でいなくなる（場面の途中で話し手だけ替える。聞き手は出したまま）
#   "line": 文字  … ミームの真上に付いて一緒に動くセリフ（画面の上の say とは別。line_color で色を変えられる）
#   "slide": [秒, 横, 縦] … その秒から画面の外へ流れていく（1秒あたりのpx。true なら出てすぐ左下へ [at, -140, 395]）。笑いながら去る返事に使う
#   "sound": 名前 … 素材の音を sounds.json の曲に差し替える
segs = []; t_acc = 0.0; windows = []
for bi, beat in enumerate(story["beats"], 1):
    dur = beat["dur"]; windows.append((t_acc, t_acc + dur)); t_acc += dur
    out = WORK / f"beat{bi:02d}.mp4"; segs.append(out)
    if "--join-only" in sys.argv and out.exists(): continue  # 場面は作り直さず、つなぎと音量だけやり直す（台本を変えたときは付けない）
    placed = []
    for a in beat["actors"]:
        at = a.get("at", 0.0); need = min(a.get("out", dur), dur) - at
        # until: 素材のこの秒から先は切れ端が映るので、その手前のコマで止める（上司のヤギ m059 は2.0秒から左に体の切れ端。2026-12-18）
        vneed = min(need, max(a["until"] - a.get("ss", 0), 0.3)) if a.get("until") else need
        info = analyze(a["file"], a.get("ss", 0), vneed, a.get("region"))
        bx, by, bw, bh = info["box"]
        maxw = a.get("maxw", 1040)
        if LAYOUT == "simple" and a.pop("behind_bubble", None):  # 頭が上で平らに切れている素材。simple には隠す吹き出しがないので使えない
            raise SystemExit(f"{a.get('id')} は頭が上で切れている素材で、新しい型（simple）では切り口が隠せません。別のミームにしてください")
        if a.get("behind_bubble"):  # 吹き出しの後ろからのぞく置き方: 素材の上の切り口を吹き出しの下の辺に隠す（頭が上で切れている素材用）
            for ph in beat["phases"]: ui_image(beat, ph, [])
            boxes = [BUBBLES.get(id(ph)) for ph in beat["phases"] if ph["t"] < dur]
            if any(b is None for b in boxes): raise SystemExit(f"behind_bubble の素材（{a.get('id')}）を置く場面は、どの段階にも吹き出し（say）が要ります（切り口が見えるため）")
            inner = max(b[0] for b in boxes) + 46, min(b[2] for b in boxes) - 46
            maxw = min(maxw, inner[1] - inner[0])
        sc = min(a.get("h", 1000) / bh, maxw / bw)
        w, h = int(bw * sc) // 2 * 2, int(bh * sc) // 2 * 2
        cx = a.get("cx", W // 2); bottom = a.get("bottom", H if info["touch_bottom"] else (H - 150 if LAYOUT == "simple" else H - 60))
        if bottom >= H and (info["cut"] or a.get("bottom", 0) >= H): bottom = H + int(info["gap"] * sc) + 14
        y = bottom - h
        top_limit = max(ui_image(beat, ph, [])[1] for ph in beat["phases"] if ph["t"] < dur) + 14
        if LAYOUT == "simple" and beat.get("stamp"):  # 大きな文字（stamp）はセリフのすぐ下。ミームはその下から（顔に文字をかぶせない）
            _si = stamp_image(beat["stamp"]["text"]); _si = _si.crop(_si.getbbox())
            beat["stamp"].setdefault("y", top_limit - 8); top_limit = beat["stamp"]["y"] + _si.height - 6
        li = line_image(a["line"], a.get("line_color", "white")) if a.get("line") else None
        if li: top_limit += li.height - 30
        if y < top_limit and not a.get("overlap_ok") and not a.get("behind_bubble"):
            cut = a.get("cut_max", 0.18 if info["touch_bottom"] else 0.10)  # 下にはみ出してよい割合（ショートの下は文字が重なる所）。左右とも切れている素材は cut_max で画面いっぱいに広げて切り口を隠す（m653。2026-12-23）
            if (top_limit + h) - H <= cut * h: y = top_limit
            else:
                h2 = int((H - top_limit) / (1 - cut)) // 2 * 2; w = int(w * h2 / h) // 2 * 2; sc = sc * h2 / h; h = h2; y = top_limit
        if a.get("behind_bubble"):
            y = min(b[3] for b in boxes) - a.get("behind_px", 44); cx = a.get("cx", (inner[0] + inner[1]) // 2)
        x = cx - w / 2
        if a.get("align") == "right": x = W - w + 24 * sc   # 素材の切り口（まっすぐな辺）を画面の端にそろえて隠す
        if a.get("align") == "left": x = -24 * sc
        loop = need > info["clip"] - a.get("ss", 0) - 0.05
        if loop: print(f"  注意: {pathlib.Path(a['file']).stem[:24]} は {info['clip']:.1f}秒しかないので、くり返して使います")
        placed.append((a, {"x": int(x), "y": int(y), "w": w, "h": h, **info, "sc": sc, "loop": loop, "need": need, "line": li}))
    base = WORK / f"beat{bi:02d}_base.png"; base_image(beat).save(base)
    phases = beat["phases"]; uis = []
    for k, ph in enumerate(phases):
        p = WORK / f"beat{bi:02d}_ui{k}.png"; ui_image(beat, ph, placed)[0].save(p)
        uis.append((p, ph["t"], phases[k + 1]["t"] if k + 1 < len(phases) else dur + 1))
    args = ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur}", "-i", str(base)]
    for a, p in placed:
        args += (["-stream_loop", "-1"] if p["loop"] else []) + ["-ss", f"{a.get('ss', 0)}", "-t", f"{p['need']:.3f}", "-i", str(ROOT / "assets/memes/raw" / a["file"])]
    for p, _, _ in uis: args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur}", "-i", str(p)]
    if beat.get("stamp"):
        sp = WORK / f"beat{bi:02d}_stamp.png"; _si = stamp_image(beat["stamp"]["text"]); (_si.crop(_si.getbbox()) if LAYOUT == "simple" else _si).save(sp)
        args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur}", "-i", str(sp)]
    nin = 1 + len(placed) + len(uis) + (1 if beat.get("stamp") else 0)  # ここから後ろの入力の番号（line の画像 → 差し替えの曲）
    for i, (a, p) in enumerate(placed, 1):
        if p["line"]:
            lp = WORK / f"beat{bi:02d}_line{i}.png"; p["line"].save(lp); p["line_in"] = nin; nin += 1
            args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{p['need']:.3f}", "-i", str(lp)]
    for i, (a, p) in enumerate(placed, 1):
        if a.get("sound"):
            sd = _SND[a["sound"]]; sf = ROOT / "assets/memes/raw" / sd["file"]
            if not sf.exists(): raise SystemExit(f"差し替えの曲のファイルがありません: {sf}")
            p["snd_args"] = ["-ss", f"{sd.get('offset', 0) + a.get('ss', 0):.3f}", "-t", f"{p['need']:.3f}", "-i", str(sf)]; p["snd_in"] = nin; nin += 1
            args += p["snd_args"]
        elif "snd_ss" in a and not a.get("mute"):  # 絵は ss から、音だけ snd_ss から（曲の頭から流す。2026-12-23）
            p["snd_args"] = ["-ss", f"{a['snd_ss']}", "-t", f"{p['need']:.3f}", "-i", str(ROOT / "assets/memes/raw" / a["file"])]; p["snd_in"] = nin; nin += 1
            args += p["snd_args"]
    fc = []; cur = "[0:v]"; n_act = len(placed)
    for i, (a, p) in enumerate(placed, 1):
        at = a.get("at", 0.0); bx, by, bw, bh = p["box"]
        R = OUTLINE if LAYOUT == "simple" and not a.get("no_outline") else 0  # 白いふち（シールの形）の太さ
        pad = f",pad={p['w'] + 2 * R}:{p['h'] + 2 * R}:{R}:{R}:color=black@0" if R else ""  # ふちの分だけ周りを空ける
        vt = f"trim=end={max(a['until'] - a.get('ss', 0), 0.3):.3f},setpts=PTS-STARTPTS," if a.get("until") and not p["loop"] else ""
        fc.append(f"[{i}:v]{vt}fps={FPS},crop={bw}:{bh}:{bx}:{by},chromakey=color={p['key']}:similarity={a.get('sim', 0.16)}:blend=0.08,{'despill=type=green:mix=%s:expand=0,' % a.get('despill', 0.35) if a.get('despill', 0.35) else ''}"
                  f"scale={p['w']}:{p['h']}:flags=lanczos,format=yuva420p{pad},split[k{i}][q{i}]")
        er = a.get("erode", 1)  # 透明のふちを削る回数（緑のふち残りを消す）
        fc.append(f"[q{i}]alphaextract" + ",erosion" * er + f"[m{i}]")
        if R:  # 抜いた形をぼかして太らせ（gblur→しきい値）、白い板にして下に敷く
            fc.append(f"[m{i}]split[ma{i}][mb{i}]")
            # format=gray を挟む（挟まないと途中で別の形式に変わり、白い板が透明にならず四角く出た。2026-12-18）
            fc.append(f"[mb{i}]gblur=sigma={R / 2},lut=y='clip((val-4)*32\\,0\\,255)',format=gray,split[da{i}][db{i}]")
            fc.append(f"[da{i}]format=yuva420p,lut=y=255:u=128:v=128:a=255[wp{i}]")
            fc.append(f"[db{i}]format=gray[dg{i}]")
            fc.append(f"[wp{i}][dg{i}]alphamerge[pl{i}]")
            fc.append(f"[k{i}][ma{i}]alphamerge[km{i}]")
            fc.append(f"[pl{i}][km{i}]overlay=0:0[st{i}]")
            fc.append(f"[st{i}]tpad=stop_mode=clone:stop_duration={dur},trim=0:{p['need']:.3f},setpts=PTS-STARTPTS+{at}/TB[a{i}]")
        else:
            fc.append(f"[k{i}][m{i}]alphamerge,tpad=stop_mode=clone:stop_duration={dur},trim=0:{p['need']:.3f},setpts=PTS-STARTPTS+{at}/TB[a{i}]")
        y_expr = f"{p['y'] - R}" if a.get("behind_bubble") else f"{p['y'] - R}+max(0\\,({at}+0.2-t)/0.2)*420"  # behind_bubble は下から出すと切り口が見えるので、その場に出す
        sl = a.get("slide"); sl = [at, -140, 395] if sl is True else sl
        mx, my = (f"+max(0\\,t-{sl[0]})*({sl[1]})", f"+max(0\\,t-{sl[0]})*({sl[2]})") if sl else ("", "")
        fc.append(f"{cur}[a{i}]overlay=x='{p['x'] - R}{mx}':y='{y_expr}{my}':eval=frame:eof_action=pass[v{i}]"); cur = f"[v{i}]"
        if p["line"]:
            lw, lh = p["line"].size; lx = min(max(p["x"] + p["w"] / 2 - lw / 2, 10), W - lw - 10); ly = p["y"] - lh + 16
            fc.append(f"[{p['line_in']}:v]format=rgba,setpts=PTS-STARTPTS+{at}/TB[ln{i}]")
            fc.append(f"{cur}[ln{i}]overlay=x='{lx:.0f}{mx}':y='{ly}+max(0\\,({at}+0.2-t)/0.2)*420{my}':eval=frame:eof_action=pass[w{i}]"); cur = f"[w{i}]"
    for k, (p, t0, t1) in enumerate(uis):
        idx = 1 + n_act + k
        fc.append(f"{cur}[{idx}:v]overlay=0:0:enable='between(t,{t0},{t1 - 0.001:.3f})'[u{k}]"); cur = f"[u{k}]"
    if beat.get("stamp"):
        idx = 1 + n_act + len(uis); st0 = beat["stamp"]["t"]
        fc.append(f"{cur}[{idx}:v]overlay=x='(W-w)/2+if(lt(t-{st0},0.45),sin((t-{st0})*70)*22,0)':y={beat['stamp'].get('y', 700)}:eval=frame:enable='gte(t,{st0})'[s]"); cur = "[s]"
    fc.append(f"{cur}format=yuv420p[vout]")
    # 音
    amix = []
    for i, (a, p) in enumerate(placed, 1):
        seg_args = p.get("snd_args") or ["-ss", f"{a.get('ss', 0)}", "-t", f"{p['need']:.3f}", "-i", str(ROOT / "assets/memes/raw" / a["file"])]
        mute = a.get("mute") and not a.get("sound")
        L = None if mute else loudness(seg_args); g = (a.get("lufs", -16) - L) if L is not None and L > -60 else 0
        if mute: g = -120  # 音を消す（2匹を同時に出し、聞き手の側は黙らせる。2026-12-19）
        ms = int(a.get("at", 0) * 1000)
        fi = f",afade=t=in:st=0:d={a['snd_fade']}" if a.get("snd_fade") else ""
        fo = f",atrim=0:{p['need']:.3f},afade=t=out:st={max(p['need'] - 0.08, 0):.3f}:d=0.08" if a.get("out") else ""  # 途中でいなくなるときに音がプツッと切れないように
        fc.append(f"[{p.get('snd_in', i)}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={g:.2f}dB{fi}{fo},adelay={ms}|{ms},apad,atrim=0:{dur}[aa{i}]"); amix.append(f"[aa{i}]")
    if amix:
        fc.append("".join(amix) + f"amix=inputs={len(amix)}:normalize=0:duration=longest,atrim=0:{dur}[aout]")
    else:
        fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{dur}[aout]")
    run(args + ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{dur}", str(out)])
    print(f"場面{bi} {dur}秒 ok", [(pathlib.Path(a['file']).stem[:20], p["key"], p["box"]) for a, p in placed])

# ---------- つなぐ → BGM → 音量 ----------
def density(seg):
    """場面の音のうち、鳴っている時間の割合（0.1秒ごとに -35dBFS を超えるか）"""
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", str(seg), "-af", "asetnsamples=4800,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    v = [float(x) for x in re.findall(r"RMS_level=(-?[\d.]+|-inf)", r.stderr.replace("-inf", "-200"))]
    if not v: return 0
    run = best = 0
    for x in v: run = run + 1 if x <= -35 else 0; best = max(best, run)
    # 1秒以上静かな所がある場面は BGM を流す（音の割合が高くても。2026-12-18: 006 の1場面目が1.3秒静かだった）。曲入りのミームは途切れないので当たらない
    return min(sum(1 for x in v if x > -35) / len(v), 0.59 if best >= 10 else 1)
lst = WORK / "concat.txt"; lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
# 絵はそのままつなぎ、音は場面ごとにぴったりの長さに切ってからつなぐ（AACのままつなぐと場面ごとに最大0.04秒ずつ余り、最後は音が0.3秒遅れて前の場面の音がはみ出していた。2026-12-23）
cat = WORK / "concat.mp4"; _n = len(segs)
_fa = ";".join(f"[{i + 1}:a]aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=0:{b['dur']},asetpts=N/SR/TB[s{i}]" for i, b in enumerate(story["beats"]))
run(["-f", "concat", "-safe", "0", "-i", str(lst)] + [x for sg in segs for x in ("-i", str(sg))]
    + ["-filter_complex", _fa + ";" + "".join(f"[s{i}]" for i in range(_n)) + f"concat=n={_n}:v=0:a=1[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", str(cat)])
total = t_acc; final = ROOT / "renders" / f"{SID}.mp4"
bg = story.get("bgm")
if bg and bg.get("beats") == "auto":
    dens = [density(sg) for sg in segs]
    bg["beats"] = [i for i, dn in enumerate(dens, 1) if dn < 0.6 and not story["beats"][i - 1].get("no_bgm")]
    print("BGM を流す場面:", bg["beats"], "（音の割合", [round(x, 2) for x in dens], "）")
if bg and bg.get("beats"):
    bfile = str(ROOT / bg["file"]); Lb = loudness(["-i", bfile]); gb = bg.get("lufs", -27) - Lb
    env = "+".join(f"clip((t-{windows[i-1][0]:.3f})/0.15\\,0\\,1)*clip(({windows[i-1][1]:.3f}-t)/0.15\\,0\\,1)" for i in bg["beats"])
    fc = (f"[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=0:{total},volume={gb:.2f}dB,volume='{env}':eval=frame[b];"
          f"[0:a][b]amix=inputs=2:normalize=0:duration=first[m]")
    mixed = WORK / "mixed.mp4"
    run(["-i", str(cat), "-stream_loop", "-1", "-i", bfile, "-filter_complex", fc, "-map", "0:v", "-map", "[m]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total}", str(mixed)])
else:
    mixed = cat
Lm = loudness(["-i", str(mixed)]); gm = max(min(-14 - Lm, 8), -8)
run(["-i", str(mixed), "-af", f"volume={gm:.2f}dB,alimiter=limit=0.75:level=false", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)])  # faststart＝再生ソフトがすぐ音と映像を読めるように。limit=0.75（約-2.5dB）は AAC にしたあとの山（真のピーク）が0dBを超えないため（2026-12-17、0.89だと+0.3dBTPの動画が出た）
print("完成:", final, f"{total:.1f}秒", "音量", round(loudness(["-i", str(final)]) or 0, 1), "LUFS")
# 音の途切れ（2026-12-18 追加: 006 の1場面目が素材の無音で1.2秒静かだった）。冒頭0.4秒以上・途中1.0秒以上の無音を知らせる
_sd = subprocess.run([FF, "-hide_banner", "-nostdin", "-i", str(final), "-af", "silencedetect=n=-38dB:d=0.4", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore").stderr
for _st, _en in zip(re.findall(r"silence_start: ([\d.]+)", _sd), re.findall(r"silence_end: ([\d.]+)", _sd)):
    _st, _en = float(_st), float(_en); _k = next((k for k, (a0, b0) in enumerate(windows) if a0 <= _st < b0), len(windows) - 1)
    if (_st < 0.3 and _en > 0.4) or _en - _st >= 1.0:
        print(f"注意: 音がほとんどない所 {_st:.1f}〜{_en:.1f}秒（{_k + 1}場面目）。ミームの ss を声の出る位置にずらすか、no_bgm を外す")

if "--snap" in sys.argv:
    times = []
    for (a, b) in windows: times += [a + 0.25, a + min(1.3, (b - a) / 2), b - 0.3]
    thumbs = []
    for k, t in enumerate(times):
        o = WORK / f"_snap_{k:02d}.jpg"; run(["-ss", f"{t:.2f}", "-i", str(final), "-frames:v", "1", "-vf", "scale=270:480", str(o)]); thumbs.append((t, Image.open(o).convert("RGB")))
    cols = 10; rows = math.ceil(len(thumbs) / cols)
    sh = Image.new("RGB", (cols * 274, rows * 500), "white"); d = ImageDraw.Draw(sh); fz = ImageFont.truetype(FONT_LABEL, 16)
    for k, (t, im) in enumerate(thumbs):
        X, Y = (k % cols) * 274, (k // cols) * 500; sh.paste(im, (X, Y + 18)); d.text((X + 2, Y), f"{t:.1f}s", fill="red", font=fz)
    sh.save(WORK / "snap.jpg", quality=85); print("確認用:", WORK / "snap.jpg")
