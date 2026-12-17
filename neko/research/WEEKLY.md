# 週次リサーチの手順（毎週月曜・定期実行で Claude が行う）

目的（ユーザー指示 2026-12-17）
- 新しい動物ミームがはやり始めたら、それも使う
- 使い方（フォーマット）は、流行っている動画をリサーチ・分析したうえで取り入れる
- ユーザーが送ったサイト以外からも、動物ミームの素材を定期的に集める
- 新しく作る動画に入れる素材は「直近（半年〜1年）で、色んな人がその素材で動画を出しているか（流行が廃れていないか）」で選ぶ

APIの使用量は1回で約2,500ユニット（1日の上限1万）。投稿・公開・予約は一切しない。返答と記録はすべて日本語。

## 1. 流行の動画を集める
`python -X utf8 build/trend_research.py --days 14 --top 36`
→ research/<日付>/ に data.json・sheet_1〜3.jpg・summary.md。memesstyle の新着素材もここで自動で保存される

## 2. 一覧画像を全部見て分析する
- sheet_1〜3.jpg を Read で全部見る（1本につき表紙＋3コマ）
- 各動画に出ている動物ミームを research/sightings.json に追記（date・meme・channel・video・how="目視"）。meme の名前は labels.json / wanted_memes.json と同じものを使う
- 台帳にも入手待ちにもないミームを見つけたら research/wanted_memes.json に足す（meme・name・q＝英語の検索語・must＝タイトルに入る語・status="未入手"・note＝どこで見たか）
- summary.md の「分析」を書く: 伸びている型／新しい動物ミーム／題材の傾向／次に試すこと
- 型の発見は research/formats.md に追記（根拠のチャンネル・1日あたり再生も書く）。同じ型が続けて伸びていれば「確度」を上げる

## 3. 素材の鮮度を測る
`python -X utf8 build/meme_freshness.py --limit 15`
→ research/freshness.json。古い順に15種類ずつ調べるので、全体を数週間で一回りする

## 4. 足りない素材を集める
- 対象: wanted_memes.json のうち status が「未入手」で、鮮度が「現役」のもの（勢い per30 の大きい順）
- WebSearch で「<英語名> green screen download」などを調べ、無料で直接ダウンロードできる配布サイトから取る
- やってよい: 配布ページのファイルを直接保存する（1回10本まで）。保存先は assets/memes/raw/<サイト名>/、出どころは同じフォルダの _source.json（url・取得日・利用条件の記載）
- やらない: YouTube・TikTok・Instagram からのダウンロード、ログインや有料が必要なもの、ボット対策を回避すること、サイトのAPIやデータベースを直接読むこと、ファイルを実行すること（ffprobe で中身を見るだけ）
- 新しく使った配布サイトは research/sources.json に記録（名前・URL・利用条件・確認日）。利用条件で禁止されていたら使わない
- 取れたら wanted_memes.json の status を「入手済み」に

## 5. 台帳を更新する
1. `python -X utf8 build/inspect_memes.py`
2. `python -X utf8 build/catalog.py` → 「未分類」に出たものは assets/memes/_peek の画像を見て assets/memes/labels.json にラベル（name・animal・emotions・note・meme・q・must）を足し、もう一度 catalog.py。_peek の画像で動物がまっすぐな線で切れている素材（切り口）は、place に置き方を書く（右や左が切れている → {"align": "right"} / {"align": "left"}、頭が上で切れている → {"behind_bubble": true}）。下が切れているのは画面の下に付くので書かなくてよい
3. 人の顔・ゲームやアニメのキャラ・UIの効果だけのものは {"skip": "理由"}

## 6. 報告
research/<日付>/report.md に短く（新しい流行の型・新しいミーム・集めた素材・鮮度が変わった素材・次の動画で試すこと）。ユーザーへの返答も同じ内容で、日本語で短く。

## 素材の選び方（動画を作るとき）
- 主役（感情の見せ場）: 鮮度「現役」だけ。勢い（per30）が大きいものを優先
- 脇役・一瞬: 「下火」まで
- 背景・小道具: 名前のない汎用の動き（寝る・パソコン等）は「未確認」でもよい
- 「少ない」は使わない
- 悲しい出来事（動物の死など）で広まったミームは、追悼の流れが落ち着くまでお金の笑いには使わない

## 自動運用の数字も見る（2026-12-17〜）
- research/performance.md（毎日の定期実行が publish/stats.mjs で更新）を読み、伸びた型・ジャンル・ミームを report.md の「次の動画で試すこと」と formats.md の「このチャンネルで使うとき」に反映する。ネタ帳 research/topic_bank.json に、今週伸びている型を使った話を足してよい
