# 横動画の素材庫（声・スライド・句ごとの時刻）を用意する。中身は第三者の写真なども含むので、公開リポジトリには暗号化したものを
# リリース「clip-bank」に置き、使う分だけ取って clips/bank/<番号>/ に戻す（git には入れない）
#   python -X utf8 clips/build/bank.py get <番号>        … 取って戻す（共通データ common も）
#   python -X utf8 clips/build/bank.py show <番号>       … 句の一覧（番号・秒・映っていたスライド・文）とスライドの一覧画像 clips/renders/bank_<番号>.jpg
#   python -X utf8 clips/build/bank.py slide <番号> <スライド番号…> … 大きめに並べる（座標の目盛り付き） clips/renders/slides_<番号>.jpg
#   python -X utf8 clips/build/bank.py pack <番号…|common>  … 手元で暗号化して clips/bank/enc/ に作る（アップロードは gh release upload clip-bank）
import sys, os, json, pathlib, subprocess, tarfile, shutil, math
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / 'build'))
CLIPS = pathlib.Path(__file__).resolve().parent.parent; BANK = CLIPS / 'bank'; ENC = BANK / 'enc'; OUT = CLIPS / 'renders'; REPO = 'fukugyoconsul-hub/shorts-investment'
OPENSSL = shutil.which('openssl') or 'openssl'


def key():
    import hashlib
    for c in (os.environ.get('NEKO_CLIENT_SECRET'), CLIPS.parent.parent / 'client_secret.json', 'C:/Users/tomoa/OneDrive/ドキュメント/claude-file/shorts-investment/client_secret.json'):
        if c and pathlib.Path(c).exists(): d = json.loads(pathlib.Path(c).read_text(encoding='utf-8')); return hashlib.sha256(('neko-clips:' + (d.get('installed') or d.get('web'))['client_secret']).encode()).hexdigest()
    raise SystemExit('client_secret.json が見つからないので鍵を作れません')
def ossl(args, src, dst):
    with open(src, 'rb') as i, open(dst, 'wb') as o: r = subprocess.run([OPENSSL, 'enc', '-aes-256-cbc', '-pbkdf2', '-iter', '200000', *args, '-pass', 'env:NEKO_KEY'], stdin=i, stdout=o, stderr=subprocess.PIPE, env=dict(os.environ, NEKO_KEY=key()))
    if r.returncode: raise SystemExit('openssl 失敗: ' + r.stderr.decode(errors='ignore')[-300:])


def pack(n):
    ENC.mkdir(parents=True, exist_ok=True); t = ENC / f'{n}.tar'
    with tarfile.open(t, 'w') as f: [f.add(p, arcname=p.relative_to(BANK).as_posix()) for p in sorted((BANK / str(n)).rglob('*')) if p.is_file()]
    ossl(['-salt'], t, ENC / f'{n}.tar.enc'); print(n, round((ENC / f'{n}.tar.enc').stat().st_size / 1e6, 1), 'MB')
def get(n):
    if (BANK / str(n) / ('bank.json' if n != 'common' else 'INDEX.md')).exists(): return print(n, 'は用意済み')
    import urllib.request
    ENC.mkdir(parents=True, exist_ok=True); e, t = ENC / f'{n}.tar.enc', ENC / f'{n}.tar'; urllib.request.urlretrieve(f'https://github.com/{REPO}/releases/download/clip-bank/{n}.tar.enc', e); ossl(['-d'], e, t)
    with tarfile.open(t) as f: f.extractall(BANK, filter='data')
    print(n, '用意しました')


def grid(n, ids, out, cols, w, ruler=False):
    from PIL import Image, ImageDraw, ImageFont
    from env import FONT_LABEL
    h = w * 9 // 16; im = Image.new('RGB', (cols * w, math.ceil(len(ids) / cols) * h), '#222222'); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT_LABEL, 20); g = ImageFont.truetype(FONT_LABEL, 13); P = (255, 0, 255)
    for i, k in enumerate(ids):
        x, y = i % cols * w, i // cols * h; im.paste(Image.open(BANK / str(n) / 'slides' / f'{k:03d}.jpg').resize((w - 4, h - 4), Image.LANCZOS), (x, y)); d.rectangle((x, y, x + 46, y + 28), fill='black'); d.text((x + 6, y), str(k), font=f, fill='yellow')
        if ruler:
            for v in range(200, 1920, 200): z = x + v * (w - 4) / 1920; d.line((z, y, z, y + h - 4), fill=P, width=1); d.text((z + 2, y + h - 22), str(v), font=g, fill=P, stroke_width=2, stroke_fill='white')
            for v in range(100, 1080, 100): z = y + v * (h - 4) / 1080; d.line((x, z, x + w - 4, z), fill=P, width=1); d.text((x + 50, z - 8), str(v), font=g, fill=P, stroke_width=2, stroke_fill='white')
    OUT.mkdir(exist_ok=True); im.save(out, quality=88); print('画像:', out)


def show(n):
    b = json.loads((BANK / str(n) / 'bank.json').read_text(encoding='utf-8')); L = b['long']; print(f"横動画 {n}: {L['title']}\nhttps://youtu.be/{L['id']} {L['sec']}秒 {L['views']:,}回再生 {L['date']}公開")
    if b.get('peaks'): print('見返されている所（ここを横動画に残すのが基本）:', '、'.join(f"句{p['n']}「{p.get('text', '')}」+{p['up']}%" for p in b['peaks'] if p.get('n')))
    for p in b['phrases']: print(f"{p['n']:4d} {p['t1'] - p['t0']:5.1f}秒 {'・'.join(map(str, p['slides'])) or '-':>7}  {p['text']}")
    if b.get('silent'): print('※この横動画にはセリフが無い（文字とBGMだけ）。台本は "silent": true で、say は [秒数, "字幕"] と書く。文は下のスライドの文字から取る'); [print(f'[スライド{k}] {v}') for k, v in b['slide_text'].items()]
    ids = list(range(1, b['slides'] + 1)); grid(n, ids, OUT / f'bank_{n}.jpg', 5 if len(ids) > 12 else 4, 380)


if __name__ == '__main__':
    m, a = sys.argv[1], sys.argv[2:]
    if m == 'pack': [pack(x) for x in a]
    elif m == 'get': get('common'); [get(x) for x in a]
    elif m == 'show': show(a[0])
    elif m == 'slide': k = [int(x) for x in a[1:]]; grid(a[0], k, OUT / f'slides_{a[0]}.jpg', 2 if len(k) > 1 else 1, 960, True)
