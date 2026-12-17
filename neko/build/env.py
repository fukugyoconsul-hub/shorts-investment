# 動く場所（クラウドの Linux／手元の Windows）の違いをここだけで吸収する
import json, os, pathlib, shutil, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent  # neko/
_WIN_FF = pathlib.Path.home() / "AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-9.0.2-full_build/bin/ffmpeg.exe"
FF = shutil.which("ffmpeg") or str(_WIN_FF)
FFPROBE = shutil.which("ffprobe") or str(pathlib.Path(FF).with_name("ffprobe" + pathlib.Path(FF).suffix))


def _first(*cands):
    for c in cands:
        if c and os.path.exists(c):
            return c
    raise SystemExit("フォントが見つかりません: " + ", ".join(str(c) for c in cands if c))


# 見出し・吹き出し・サムネイルの太いゴシック。クラウドは Noto Sans CJK JP Black（無料・再配布可）、手元の Windows は HG創英角ゴシックUB
FONT_BOLD = _first(os.environ.get("NEKO_FONT"),
                   "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
                   "C:/Windows/Fonts/HGRSGU.TTC")
# 確認用の一覧画像のラベル（動画には出ない）
FONT_LABEL = _first(os.environ.get("NEKO_FONT_LABEL"),
                    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
                    "C:/Windows/Fonts/meiryob.ttc")


def yt_access_token():
    """YouTube Data API の読み取り用アクセストークン。
    手元: ~/.claude/secrets/tac-youtube-token.json（読み取り専用）／クラウド: リポジトリ直下の client_secret.json＋youtube-token.json
    （書き込み権限もあるトークンだが、リサーチでは search・videos.list などの読み取りだけに使う）"""
    p = pathlib.Path(os.path.expanduser("~/.claude/secrets/tac-youtube-token.json"))
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        cid, cs, rt = d["client_id"], d["client_secret"], d["refresh_token"]
    else:
        base = pathlib.Path(os.environ.get("NEKO_SECRETS", ROOT.parent))
        c = json.loads((base / "client_secret.json").read_text(encoding="utf-8"))
        c = c.get("installed") or c.get("web")
        t = json.loads((base / "youtube-token.json").read_text(encoding="utf-8"))
        cid, cs, rt = c["client_id"], c["client_secret"], t["refresh_token"]
    body = urllib.parse.urlencode({"client_id": cid, "client_secret": cs, "refresh_token": rt, "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", body))["access_token"]
