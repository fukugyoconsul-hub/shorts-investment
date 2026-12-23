# 動物ミームのショート（TACグループ用）

- 目的: 投資系ショートを「猫ミーム」風にしてファン（登録者）を増やす。ナレーションなし、動物ミーム素材＋BGM＋字幕で1本1ストーリー
- 流し先: 自動運用中のTACグループ（shorts-investment）を切り替える。導線はメインチャンネルへ軽く（コメント「メインチャンネルもやってます。遊びに来てね」＋プロフィールのリンク）。LINE・教材へは直接誘導しない
- 題材（ユーザー指定 2026-12-17）: お金／副業／投資／FX／マルチや詐欺に遭った（遭いかけた）話／税金などお金に直結する政策への不満・悲しみ／男女や年齢別のお金の使い方／ビジネス／会社員の日常（退屈・しんどい・悲しい系）。ほかも色々試す
- 動物: 猫に限らず、動物系ミームなら何でも（叫ぶ鳥・笑う犬など）
- 参考の分析: tac-product-launch/docs/2026-12-17_neko-meme-analysis.md（ほのぼの猫ミーム全275本）。強い型は「お金の棒グラフ」「時系列・段階」「左右の比較」

## 素材
- `assets/memes/raw/<配布元>/` … 素材本体。memesstyle は一覧ページの配布リンクから保存（2026-12-17、83本・約79MB、背景はすべてグリーン・音あり）。出どころは各フォルダの `_source.json`
- `assets/memes/labels.json` … ラベル（キー＝「配布元/ファイル名」。name・animal・emotions・note・meme・q・must、使わないものは skip）
- `assets/memes/catalog.json` … 台帳（catalog.py が labels と鮮度から作る。id は作るたびに振り直す）。感情は joy/smug/shock/anger/sad/tired/talk/misc
- `assets/memes/素材一覧.md`、`素材一覧_感情別.jpg` … 人が見る用（感情ごと・鮮度順）
- 使わない: 人の顔2本、ゲームのキャラ（Teemo）2本。40選のまとめ動画（363秒）はあとで切り分け
- 入手待ち: research/wanted_memes.json（叫ぶ青い鳥・白い鳥・にっこり柴犬・涙目の猫など。YouTube・TikTokからは落とさない）

## 素材の選び方（ユーザー指定 2026-12-17）
- 「直近（半年〜1年）で、色んな人がその素材で動画を出しているか（流行が廃れていないか）」で選ぶ
- build/meme_freshness.py が、YouTube検索（直近365日・新しい順50本）で名前の入った動画を出した「別々のチャンネル数」と、週次リサーチの目視（research/sightings.json）から判定 → research/freshness.json
- 現役（直近180日に5チャンネル以上）＝主役OK／下火＝脇役・一瞬／未確認（名前のない汎用の動き）＝背景・脇役だけ／少ない＝使わない
- 悲しい出来事で広まったミーム（例: 子ザルのパンチの追悼）は、お金の笑いに使わない

## 週次リサーチ（毎週月曜9:00・定期実行「【毎週月曜】動物ミームの流行リサーチと素材集め」）
- 手順は research/WEEKLY.md。流行の動画（trend_research.py）→ 一覧画像を見て型と新しいミームを記録 → 鮮度（meme_freshness.py）→ 足りない素材を無料配布サイトから集める → 台帳更新 → report.md
- 流行の型の記録: research/formats.md（動画を作るときはここから型を選ぶ）
- 見張るチャンネル: research/watch_channels.json（上位に2本以上入ったチャンネルを自動で足す）。配布サイト: research/sources.json
- API使用量は1回で約2,500ユニット
- 権利: 素材サイトに利用規約がない。曲入りの素材は著作権の申し立て（Content ID）を受けることがある（ユーザーは承知のうえで「音ごと使う」を選択）

## 動画を作る（2026-12-17 試作1本目）
- 台本: `stories/<id>.json`（場面ごとに 背景・赤い小箱・セリフ・ミーム）。書式は research/STORY_GUIDE.md、手本は samples/redo/003_bonus.json（2026-12-18〜の型）、素材ごとの指定は build/make_short.py の頭に説明
- 書き出し: `python -X utf8 build/make_short.py stories/<id>.json --snap` → renders/<id>.mp4、確認用のコマ一覧 build/<id>/snap.jpg（必ず見る）
- サムネイル: `python -X utf8 build/make_thumb.py stories/<id>.json` → renders/<id>_thumbnail.png（大きな数字・強い色・オチは伏せる）
- 背景: assets/bg/（32枚。一覧は assets/bg/INDEX.md。ComfyUI・RealVisXL で生成。生成の指示は build/proto1/bg_jobs.json と build/bg_jobs_library.json）。ComfyUI は ~/.claude/skills/script-to-video/scripts/start_services.ps1 で起動
- BGM: 国内の定番曲11曲（assets/memes/raw/bgm/。2026-12-23〜）を優先し、合う曲が無いときだけ assets/bgm/ の6曲（Kevin MacLeod・CC BY 3.0。TACグループの自動運用と同じライブラリ。曲調とクレジットは assets/bgm/INDEX.md）。概要欄にクレジット必須（台本の bgm.credit を publish.mjs が入れる）
- 音のルール: 曲の入ったミームの場面にはBGMを重ねない。効果音だけ・無音の場面だけ一定の小さい音量でBGM。台本の bgm.beats を "auto" にすると、ミームの音が鳴っている時間が6割未満の場面を自動で選ぶ（場面に no_bgm: true で除外）。全体 -14 LUFS
- ミームの中身を見る: `python -X utf8 build/meme_sheet.py m006 m027 ...` → build/_memes/sheet.jpg（0.5秒おきのコマと音の大きさ。黒いコマ・白い余白・切り口を見て ss・dur を決める）
- 見た目（2026-12-18〜、layout: simple）: 背景の写真を全面に／黒帯の題名（赤＋黄）を全編固定／赤い小箱（段階・金額）／白い縁取りのセリフ（枠なし）／お金の増減は大きな縁取り文字（pop）／白いふちの大きなミーム／名前は縁取り文字。再生数上位の猫ミーム（ほのぼの猫ミームなど）を測ってそろえた（ユーザー「枠が多すぎて観づらい」）
- 12/17までの見た目（layout: classic。stories/001〜008）: 黒い見出し／赤い段階タグ／残高と色のメーター／増減の黒い帯／白地に緑の枠の吹き出し／名前ラベル。最後を最初と同じ場面にしてループさせる
- ループ（ユーザー指示 2026-12-17「最後はループするようにいい感じのところで切ったら再生数稼げそう」）: 最後に最初の場面を繰り返さない。最後は「冒頭の直前の状態」で切る（例: 24日・残高320円で終わり → 冒頭が25日・残高320円 → 給料）。切る位置はミームの音の切れ目（無音）を測って選ぶ
  - ただしオチのある話はループ型でなくてよい（ユーザー 2026-12-17）。オチで終える

## クラウドでの自動運用（2026-12-17 夜〜、ユーザー指示「クラウド上で全て自動化させてください」）
- 置き場所: リポジトリ fukugyoconsul-hub/shorts-investment の neko/（このフォルダ）。手元の C:\video-projects\neko-meme-shorts は旧い作業場所（手元の定期実行は止めた）
- ワークフロー: .github/workflows/neko.yml（Neko Meme Shorts）。content/production-mode.json が neko-cloud のとき
  - 毎日: daily-pipeline.yml（GitHub の定時＋外部の定時トリガー。1日4回）から task=daily で呼ばれ、在庫が6本を切った分だけ Claude Code が cloud/daily.md の手順で作って予約投稿（1回最大3本）
  - 毎週月曜 9:00: weekly-research.yml から task=weekly（cloud/weekly.md。WEEKLY.md の手順）
  - 手動: Actions タブの Neko Meme Shorts → Run workflow（task=daily／weekly／render-test、extra_videos で上乗せ）
  - 試作（投稿しない）: task=samples・samples=本数。手順は cloud/samples.md、台本は samples/、動画・サムネイル・コマ一覧は成果物「samples」に14日残る（2026-12-17 ユーザー指示「一旦、プラスで10本ほど作って下さい。それらのクオリティーを確認してからきめる」）
- 実行の記録: research/run_log.md（新しい順）。動画ごとの記録は publish/published.json、数字は research/performance.md
- ミーム素材: 第三者の動画・曲入りなので、公開リポジトリには assets/memes/enc/ に1本ずつ暗号化して置く（build/memes_crypt.py。鍵は GitHub Secrets の GOOGLE_CLIENT_SECRET_JSON から作るので新しい秘密情報は要らない）。実行時に raw/ へ戻し、新しく集めた素材は実行の最後に自動で暗号化して残す。手元で素材を足したら `python -X utf8 build/memes_crypt.py encrypt` してからコミット
- フォント: クラウドは Noto Sans CJK JP Black（HG創英角ゴシックUB は Windows 付属で再配布できないため）。場所の違いは build/env.py にまとめた
- 背景: クラウドでは新しい背景を作れない（ComfyUI は手元の GPU）。足りない背景は run_log.md に「欲しい背景」として残る
- 認証: ワークフローが GitHub Secrets（GOOGLE_CLIENT_SECRET_JSON・YOUTUBE_TOKEN_JSON・GOOGLE_SERVICE_ACCOUNT_JSON・CLAUDE_CODE_OAUTH_TOKEN）からリポジトリ直下に書き出す。旧形式の自動運用と同じもの
- 公開リポジトリなので、実行のログも誰でも見られる。秘密の中身は表示しない

## 自動運用（手元のPCで作っていた頃の記録）（2026-12-17〜、ユーザー指示「猫ミーム統一で自動運用し始めてください」）
- チャンネル: TACグループ（@tac_group・UC9nkp9qN8BBGejL-TppCy5w）。投稿枠は毎日 8:00・16:00（JST）、常に3日分（6本）を予約
- 定期実行「【毎日】猫ミームショートを作ってTACグループに予約投稿」（neko-meme-daily-production、毎日10:30・21:30）: 在庫が6本を切った分だけ、ネタ帳 → 台本 → 書き出し → コマとサムネイルを目で確認 → 予約投稿。手順と禁止事項は research/STORY_GUIDE.md
- ネタ帳: research/topic_bank.json（使ったら used に台本の id。10本を切ったら足す）
- 再生リスト: `node publish/playlist.mjs [--dry]`（公開中のショート全部＋予約中を「shorts動画」に入れる。publish.mjs と毎日の実行からも動く。2026-12-23）
- 在庫と投稿枠（最低6本・上限なし。2026-12-23）: `node publish/slots.mjs [--target 6] [--max 3]`
- 予約投稿: `node publish/publish.mjs stories/<id>.json --slot <ISO>`（台本の qa.ok が true でないと上げない。同じ台本は2回上げない。途中で止まったら同じコマンドで続き）。やること: 動画（カテゴリ エンタメ・予約公開）→ サムネイル（JPEG）→ クラウドの在庫 C:\video-projects\tac-group-repo の content/used-topics.json に style:"neko" で追記して push → 管理シート（TACグループタブ）に「予約済み」で記入。記録は publish/published.json
- 差し替え: `node publish/swap.mjs stories/<id>.json`（同じ日時に上げ直す）。**古い版は非公開で残るので、同じ回のうちに一覧をユーザーに見せ、了承を得て消すまでを1セットにする**（2026-12-23 ユーザー指示「重複してしまうので古いほうは削除すること」）。洗い出しは `node build/_list_private.mjs --api`、消すときは build/_delete_old8.mjs を手本に、確認したIDだけの専用スクリプトで先に --dry
- **1日1本**（2026-12-24 ユーザー指示）: 祝日・行事の日（research/seasonal.json の holidays と items）は動物ミーム、普通の日は動物ミームか横動画の切り抜きのどちらか。publish.mjs・clip.mjs・reschedule.mjs が、同じ日の2本目と行事の日の切り抜きを止める
- 予約日時の付け替え: `NEKO_CHANNEL=main node publish/reschedule.mjs <台本のid か clip_…> <ISO> [--dry]`（YouTube・投稿動画一覧シート・投稿記録・在庫をまとめて直す）
- 横動画の切り抜きの予約: `NEKO_CHANNEL=main node publish/clip.mjs <設定.json> [--dry]`。動物ミームが入っている普通の日に入れるときは、先に reschedule.mjs で動物ミームを空いている日に動かす
- **横動画の切り抜きの自動化**（2026-12-24 ユーザー「切り抜きも自動化」「動物系ミーム3～5に対して、切り抜き系は1」）: 毎日の実行で動物ミームの在庫が足りていれば、`publish/clip_slots.mjs` が切り抜きの番かを見て（前の切り抜きから5日後・普通の日・10日以上先・28日先まで）、番なら cloud/clip.md の手順で Claude が1本作って予約する。作り方は clips/GUIDE.md、題材は clips/queue.json、声とスライドはリリース「clip-bank」（暗号化。clips/build/bank.py）。手動は Actions の neko.yml で task=clip／clip-trial（投稿しない）／clip-publish（stories に台本の場所）
- **本編へのボタン（関連動画）は API で付けられない**。予約のあと、ユーザーの依頼で手元の Claude が Studio で付け、published-clips.json の related を true にして push する。`publish/clip_guard.mjs` が毎日見て、公開まで48時間を切ってもボタンが無いものは後ろの枠へ回す
- 旧形式の残り（2026-12-17 ユーザー指示「旧型式6本も、6本が無くなるまでは1日あたり1本ずつ同時に投稿」）: 12/17 8:00 のあと 12/18〜12/22 の 12:00 に1日1本。猫ミームは同じ期間も 8:00・16:00。slots.mjs の在庫は猫ミームだけ数える
- 認証: TACグループ自動運用のフォルダ（OneDrive\ドキュメント\claude-file\shorts-investment）の client_secret.json・youtube-token.json・service-account.json をその場で読むだけ（コピーしない）
- 数字: `node publish/stats.mjs` → research/performance.md（動画・型・ジャンルごとの1日あたり再生、平均視聴率）
- クラウド側（fukugyoconsul-hub/shorts-investment）: content/production-mode.json が neko-local の間は旧形式を作らない（cloud に戻すと再開）。watchdog が公開確認・シートのステータス更新・案内コメント（猫ミームは「メインチャンネルもやってます。遊びに来てね」＋URLだけ）を続ける。詳しくは SPEC.md の11章
- PC とアプリが起動していないと作れない。3日以上止まると在庫が切れ、watchdog が管理シートに「バッファ残量警告」を書く

## 作り直し
- 素材を集め直す: `python -X utf8 -I build/fetch_memesstyle_direct.py <一覧ページのHTMLのフォルダ>`
- 中身を調べる: `python -X utf8 build/inspect_memes.py` → 鮮度: `python -X utf8 build/meme_freshness.py --limit 15` → 台帳: `python -X utf8 build/catalog.py`

## 踏んだ罠
- 2026-12-17 memesstyle の個別ページは中身を後から読み込むので、curl ではリンクが取れない。一覧ページのHTMLには配布リンクが入っている（日本語のファイル名は URL エンコードして取る。1本は `&#x27;` 入りの名前で二重に出ていた）
- サイトのデータベースを直接読む方法は、自動の安全チェックで止められた。使わない

- 2026-12-17 鮮度の検索で、名前が一般的すぎる語（angry cat 等）は50本が数日で埋まり、ほぼ必ず「現役」になる。名前のない汎用の動きは目視の記録で判断する
- 2026-12-17 API の日付は UTC。記録の日付は日本時間（date.today()）でそろえる
- 2026-12-17 ffmpeg の despill は mix が小さいほど強い。黄色い素材（バナナ猫）は橙〜赤に転ぶので despill=0、ふちの緑は sim=0.24＋erode で消す
- 2026-12-17 範囲を測るコマを素材の長さより先で取ると、前のコマの画像を読んでしまう（叫ぶ猫の範囲が切れた）。長さを測ってその中で取り、コマは実行ごとに別名で書く
- 2026-12-17 ffmpeg のパスに "ffmpeg-9.0.2" が入っているので、文字の置き換えで ffprobe のパスを作らない（with_name で作る）
- 2026-12-17 素材の写る範囲が元動画の切り口でまっすぐ切れている素材（叫ぶ猫 Thurston）は align=right で切り口を画面の端にそろえる
- 2026-12-17 一部のファイル名は日本語の濁点の表し方が違い、手で打った名前では見つからない。台本のファイル名は catalog.json からコピーする
- 2026-12-17 一部の素材は頭のコマが真っ黒（口説く猫 m027、ヤギと「は？」の猫 m033）。ss を 0.5 以上にする。叫ぶ猫 m006 は緑の外側が白い余白で、抜けずに白い板が出るので使わない
- 2026-12-17 チピチピ猫 m015 のように顔が素材の端で切れているものは、画面の真ん中に置くと切り口が浮いて見える。下の端に付けて置けないなら別のミームにする
- 2026-12-17 サムネイルの PNG は 2MB を超えて YouTube に上げられないことがあるので、publish.mjs が JPEG にしてから上げる
- 2026-12-17 tac-group-repo にはコミットの名前が入っていなかった。このリポジトリだけ user.name=businessfxtrader-rgb を設定済み（これまでの手動コミットと同じ）
