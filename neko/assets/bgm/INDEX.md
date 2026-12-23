# BGM（2026-12-23 ユーザー「国内である程度流行っているBGMで、かつ動画とマッチしそうなもの」「もしくは、BGMの主張を下げる」）

選び方: まず下の「国内の定番曲」から話の気持ちに合う曲を選ぶ。1つ前の動画と同じ曲・直前7本で2本以上使った曲は make_short.py が止める。
台本の bgm.file と bgm.credit に下の値をそのまま書く。音量は `"lufs": -27`（曲が目立つ・話に合いきらないときは -31）。

## 国内の定番曲（OpenTracks＝旧DOVA-SYNDROME。日本の動画でよく使われるフリーBGM。商用・加工OK、クレジットは任意。数字は2026-12-23の配布サイトのダウンロード数）
| 曲 | 合う場面 | file | credit | DL数 |
|---|---|---|---|---|
| なんでしょう？ | とぼけ・「ん？」という日常。上司の質問、気まずい会話、おかしな金銭感覚 | `assets/memes/raw/bgm/nandeshou.m4a` | `BGM: なんでしょう？ / KK（OpenTracks）` | 597,706 |
| 昼下がり気分 | ゆるくておしゃれな日常。休日・カフェ・平和な始まり | `assets/memes/raw/bgm/hirusagari.m4a` | `BGM: 昼下がり気分 / KK（OpenTracks）` | 432,390 |
| ほんわかぷっぷー | のほほん・小さな幸せ。給料日・ごほうび・家族 | `assets/memes/raw/bgm/honwaka.m4a` | `BGM: ほんわかぷっぷー / もっぴーさうんど（OpenTracks）` | 340,359 |
| Cat life | 動物・明るい日常。会社員の1日・あるある全般 | `assets/memes/raw/bgm/catlife.m4a` | `BGM: Cat life / GT-K（OpenTracks）` | 286,128 |
| 追いかけっこキャッハー | 速いドタバタ。寝坊・仕事に追われる・相場が急に動く・大はしゃぎ | `assets/memes/raw/bgm/oikakekko.m4a` | `BGM: 追いかけっこキャッハー / 今川彰人オーケストラ（OpenTracks）` | 254,346 |
| おやおや？ | 「なんか妙だな」。うますぎる話・勧誘・隠しごと・いやな予感 | `assets/memes/raw/bgm/oyaoya.m4a` | `BGM: おやおや？ / KK（OpenTracks）` | 70,035 |
| 野良猫は宇宙を目指した | 前向きで少し切ないバンド曲。見返してやる・目標・年の終わり | `assets/memes/raw/bgm/noraneko.m4a` | `BGM: 野良猫は宇宙を目指した / しゃろう（OpenTracks）` | 486,077 |
| Morning | さわやかな朝・出発。月曜の朝・仕事始め・新しい挑戦 | `assets/memes/raw/bgm/morning.m4a` | `BGM: Morning / しゃろう（OpenTracks）` | 694,745 |
| 10℃ | 冬の朝の静けさ・さみしさ。ひとり暮らし・冬・独身の夜（共感のオチ） | `assets/memes/raw/bgm/10c.m4a` | `BGM: 10℃ / しゃろう（OpenTracks）` | 427,867 |
| 2:23 AM | 夜ふかし・静かでおしゃれ。夜中のチャート・考えごと・副業 | `assets/memes/raw/bgm/223am.m4a` | `BGM: 2:23 AM / しゃろう（OpenTracks）` | 644,093 |
| Escort | やさしいピアノ。別れ・感謝・親・しみじみ終わる話 | `assets/memes/raw/bgm/escort.m4a` | `BGM: Escort / もっぴーさうんど（OpenTracks）` | 196,725 |

- 音源だけを配ることは規約で禁止されているため、公開リポジトリには暗号化したもの（assets/memes/enc/bgm/）だけを置く。raw/bgm/ はクラウドが実行のときに戻す。先頭75秒だけに切ってある（元の曲は手元の clip-shorts/src/bgm_jp）
- 新しい曲を足すときは、OpenTracks などのダウンロード数・日本のショートの「音楽」欄で国内でよく使われていることを確かめてから

## 予備（Kevin MacLeod・CC BY 3.0。概要欄にクレジットが必要）
Monkeys Spinning Monkeys と Sneaky Snitch は日本でもよく知られているので、合う話ならたまに使ってよい。ほかの4曲は、上に合う曲が無いときだけ。

### Monkeys Spinning Monkeys — コミカル・ドタバタ（日常・お金のドタバタ）
- file: `assets/bgm/monkeys-spinning-monkeys.mp3`
- credit: `Music: Monkeys Spinning Monkeys by Kevin MacLeod (incompetech.com) Licensed under Creative Commons: By Attribution 3.0 http://creativecommons.org/licenses/by/3.0/`

### Sneaky Snitch — コミカル・こそこそ（詐欺・勧誘・隠しごと）
- file: `assets/bgm/sneaky-snitch.mp3`
- credit: `Music: Sneaky Snitch by Kevin MacLeod (incompetech.com) Licensed under Creative Commons: By Attribution 3.0 http://creativecommons.org/licenses/by/3.0/`

### Wallpaper — 明るいコーポレート（会社・ビジネス）
- file: `assets/bgm/wallpaper.mp3`
- credit: `Music: Wallpaper by Kevin MacLeod (incompetech.com) Licensed under Creative Commons: By Attribution 3.0 http://creativecommons.org/licenses/by/3.0/`

### Mysterioso March — ミステリアス（怪しい話・不安）
- file: `assets/bgm/mysterioso-march.mp3`
- credit: `Music: Mysterioso March by Kevin MacLeod (incompetech.com) Licensed under Creative Commons: By Attribution 3.0 http://creativecommons.org/licenses/by/3.0/`

### Level Up — エネルギッシュ（成功・ランキング・比較）
- file: `assets/bgm/level-up.mp3`
- credit: `Music: Level Up by Kevin MacLeod (incompetech.com) Licensed under Creative Commons: By Attribution 3.0 http://creativecommons.org/licenses/by/3.0/`

### Deliberate Thought — 落ち着いた・考える（心理実験・二択）
- file: `assets/bgm/deliberate-thought.mp3`
- credit: `Music: Deliberate Thought by Kevin MacLeod (incompetech.com) Licensed under Creative Commons: By Attribution 3.0 http://creativecommons.org/licenses/by/3.0/`
