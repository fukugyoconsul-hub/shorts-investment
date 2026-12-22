# ミーム素材（第三者が作った動画・曲入りのもの）は公開リポジトリにそのまま置かない。
# 1ファイルずつ暗号化して assets/memes/enc/ に置き、クラウドで動かすときに assets/memes/raw/ へ戻す。
# 鍵: YouTube 用の OAuth クライアント（client_secret.json の client_secret）から作る。
#     GitHub Secrets の GOOGLE_CLIENT_SECRET_JSON と同じものなので、新しい秘密情報は要らない。鍵そのものはどこにも書かない。
# 使い方:
#   python -X utf8 build/memes_crypt.py encrypt   … raw/ にあって enc/ に無い・中身が変わった素材だけ暗号化（manifest.json に記録）
#   python -X utf8 build/memes_crypt.py decrypt   … enc/ から raw/ へ戻す（中身のハッシュが manifest と合うか確かめる）
#   client_secret.json の場所: 環境変数 NEKO_CLIENT_SECRET、なければリポジトリ直下（クラウド）、なければ手元の自動運用フォルダ
import hashlib, json, os, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent  # neko/
RAW, ENC = ROOT / "assets/memes/raw", ROOT / "assets/memes/enc"
MAN = ENC / "manifest.json"
EXT = {".mp4", ".mov", ".webm", ".m4a"}  # .m4a は素材の音の差し替え用の曲（sounds.json。2026-12-23）
OPENSSL = shutil.which("openssl") or "openssl"


def key():
    cands = [os.environ.get("NEKO_CLIENT_SECRET"), ROOT.parent / "client_secret.json",
             "C:/Users/tomoa/OneDrive/ドキュメント/claude-file/shorts-investment/client_secret.json"]
    for c in cands:
        if c and pathlib.Path(c).exists():
            d = json.loads(pathlib.Path(c).read_text(encoding="utf-8"))
            c2 = d.get("installed") or d.get("web")
            return hashlib.sha256(("neko-memes:" + c2["client_secret"]).encode()).hexdigest()
    raise SystemExit("client_secret.json が見つからないので鍵を作れません")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def ossl(args, src, dst, k):
    # ファイル名は渡さず標準入出力でやりとりする（Windows の openssl は日本語のファイル名を開けないため）
    env = dict(os.environ, NEKO_KEY=k)
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        r = subprocess.run([OPENSSL, "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000"] + args + ["-pass", "env:NEKO_KEY"],
                           stdin=fi, stdout=fo, stderr=subprocess.PIPE, env=env)
    if r.returncode:
        raise SystemExit("openssl 失敗: " + r.stderr.decode(errors="ignore")[-500:])


mode = sys.argv[1] if len(sys.argv) > 1 else ""
man = json.loads(MAN.read_text(encoding="utf-8")) if MAN.exists() else {}
k = key()
if mode == "encrypt":
    n = 0
    for p in sorted(RAW.glob("*/*")):
        if p.suffix.lower() not in EXT:
            continue
        rel = p.relative_to(RAW).as_posix()
        if rel.startswith("greenscreenmemes/"):  # 配布元からクラウドが取るので暗号化しない（2026-12-22、全部を暗号化して2.6GBになりかけた）
            continue
        h = sha(p); out = ENC / (rel + ".enc")
        if man.get(rel) == h and out.exists():
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        ossl(["-salt"], p, out, k)
        man[rel] = h; n += 1
    MAN.write_text(json.dumps(dict(sorted(man.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"暗号化: 新しく {n} 本（全部で {len(man)} 本）")
elif mode == "decrypt":
    n = bad = 0
    for rel, h in man.items():
        src = ENC / (rel + ".enc"); dst = RAW / rel
        if dst.exists() and sha(dst) == h:
            continue
        if not src.exists():
            print(f"見つからない: {rel}"); bad += 1; continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        ossl(["-d"], src, dst, k)
        if sha(dst) != h:
            print(f"中身が合わない（鍵が違う？）: {rel}"); bad += 1; continue
        n += 1
    print(f"復号: {n} 本（全部で {len(man)} 本、問題 {bad} 本）")
    if bad:
        sys.exit(1)
else:
    raise SystemExit("使い方: memes_crypt.py encrypt|decrypt")
