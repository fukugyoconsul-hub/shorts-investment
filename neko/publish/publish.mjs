// 猫ミームショートを TACグループへ予約投稿し、サムネイル・used-topics.json（クラウドの在庫）・管理シートに記録する
// 使い方: node publish/publish.mjs stories/<id>.json --slot 2026-12-19T23:00:00.000Z
//   ・台本の qa.ok が true（コマ一覧とサムネイルを目で確かめた）でないと上げない
//   ・同じ台本を2回上げない。途中で止まったら、同じコマンドで残りの手順だけやり直す（--slot は不要）
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import {
  ROOT, REPO, MAIN_CHANNEL_URL, SPREADSHEET_ID, SHEET_NAME, PUBLISHED, TOPICS, TARGET, MAIN_SETTINGS,
  readJson, writeJson, youtubeClient, sheetsClient, git, usedTopics, jstLabel,
} from "./common.mjs";
import { upsertMainSheet } from "./mainsheet.mjs";
import { syncShortsPlaylist } from "./playlist.mjs";
import { eventProblem, markEventUsed, SEASONAL } from "./events.mjs";
// メインで hold の間は予約せず非公開でストック（ユーザーが確かめてから予約する）
const HOLD = TARGET === "main" && MAIN_SETTINGS.hold === true;

const storyPath = path.resolve(process.argv[2]);
const story = readJson(storyPath);
const SID = story.id;
const si = process.argv.indexOf("--slot");
const slotArg = si > 0 ? process.argv[si + 1] : null;
const up = story.upload ?? {};
const pub = readJson(PUBLISHED, {});
let rec = pub[SID];

const video = path.join(ROOT, "renders", `${SID}.mp4`);
const thumbPng = path.join(ROOT, "renders", `${SID}_thumbnail.png`);
const fail = (m) => { console.error("止めました: " + m); process.exit(1); };

// ---- 上げる前の確認 ----
if (!rec) {
  if (!slotArg) fail("--slot（投稿枠）がありません");
  if (new Date(slotArg).getTime() < Date.now() + 30 * 60e3) fail(`投稿枠が近すぎるか過去です: ${slotArg}`);
  if (!story.qa?.ok) fail("台本の qa.ok が true ではありません（コマ一覧とサムネイルを確かめてから true にする）");
  if (!fs.existsSync(video)) fail(`動画がありません: ${video}`);
  if (!fs.existsSync(thumbPng)) fail(`サムネイルがありません: ${thumbPng}`);
  if (!up.title || !up.hook) fail("台本の upload.title / upload.hook がありません");
  if (TARGET !== "main") fail("猫ミームはメインチャンネルだけに上げる（NEKO_CHANNEL=main）。TACグループには上げない（2026-12-20 ユーザー指示）");
  const why = eventProblem(story, slotArg); if (why) fail(why); // 行事の日・触れない日（2026-12-23 ユーザー指示）
  if (/第\s*[0-9０-９一二三四五六七八九十]+\s*弾/.test(up.title + up.hook + JSON.stringify(story.thumb ?? {}))) fail("タイトル・サムネイルに「第○弾」を入れない（2026-12-20 ユーザー指示: 初見でも心から楽しめるように）");
  if ([...up.title].length > 100) fail(`タイトルが100字を超えています（${[...up.title].length}字）`);
  if (/https?:\/\//.test(up.title + up.hook)) fail("タイトル・説明の一言にURLを入れない");
  for (const [k, p] of Object.entries(pub)) if (p.title === up.title && !p.replaced) fail(`同じタイトルが投稿済みです（${k}）`);  // replaced＝swap.mjs で差し替えた旧版（非公開）
}

// ---- 概要欄 ----
const hashtags = ["#猫ミーム", "#shorts", ...(up.hashtags ?? [])].filter((v, i, a) => a.indexOf(v) === i).slice(0, 8);
const bgmUsed = story.bgm?.credit && (story.bgm.beats === "auto" || (story.bgm.beats ?? []).length);
const description = [
  up.hook,
  ...(TARGET === "main" ? [] : ["", "メインチャンネルもやってます。遊びに来てね", MAIN_CHANNEL_URL]),
  ...(bgmUsed ? ["", story.bgm.credit.replace(" Licensed", "\nLicensed").replace(" http", "\nhttp")] : []),
  "",
  hashtags.join(" "),
].join("\n");

const { youtube } = await youtubeClient();

// ---- 1. 動画を予約投稿 ----
if (!rec) {
  console.log(`アップロード中（予約: ${jstLabel(slotArg)}）: ${up.title}`);
  const res = await youtube.videos.insert({
    part: ["snippet", "status"],
    requestBody: {
      snippet: {
        title: up.title,
        description,
        tags: ["猫ミーム", "動物ミーム", ...(up.tags ?? [])].slice(0, 15),
        categoryId: "24", // エンターテインメント
        defaultLanguage: "ja",
        defaultAudioLanguage: "ja",
      },
      status: { privacyStatus: "private", ...(HOLD ? {} : { publishAt: slotArg }), selfDeclaredMadeForKids: false },
    },
    media: { body: fs.createReadStream(video) },
  });
  rec = { videoId: res.data.id, publishAt: slotArg, title: up.title, format: story.format ?? null, genre: story.genre ?? null, ending: story.ending ?? null,
          memes: [...new Set(story.beats.flatMap((b) => b.actors.map((a) => a.file ?? a.id)))], uploadedAt: new Date().toISOString(), ...(HOLD ? { hold: true } : {}) };
  pub[SID] = rec; writeJson(PUBLISHED, pub);
  if (markEventUsed(story, slotArg)) console.log("OK: seasonal.json の used に記録");
  console.log(`OK: https://youtube.com/shorts/${rec.videoId}`);
}

// ---- 2. サムネイル（PNG は 2MB を超えるので JPEG にする） ----
if (!rec.thumb) {
  try {
    const jpg = thumbPng.replace(/\.png$/, ".jpg");
    const r = spawnSync(process.env.PYTHON ?? "python", ["-c", `from PIL import Image; Image.open(r"${thumbPng}").convert("RGB").save(r"${jpg}", quality=88)`], { encoding: "utf-8" });
    if (r.status) throw new Error(r.stderr);
    await youtube.thumbnails.set({ videoId: rec.videoId, media: { mimeType: "image/jpeg", body: fs.createReadStream(jpg) } });
    rec.thumb = true; writeJson(PUBLISHED, pub); console.log("OK: サムネイル");
  } catch (e) { console.error("サムネイル失敗（あとで同じコマンドでやり直せます）:", e.message); }
}

// ---- 3. クラウドの在庫（used-topics.json）に記録 ----
if (!rec.repo) {
  try {
    const topics = usedTopics();
    if (!topics.some((t) => t.videoId === rec.videoId)) {
      topics.push({ title: rec.title, topics: [up.hook], date: new Date().toISOString().slice(0, 10), publishedAt: rec.publishAt,
                    videoId: rec.videoId, category: "猫ミーム", format: story.format ?? "neko", style: "neko", storyId: SID, ...(rec.hold ? { hold: true } : {}) });
      writeJson(TOPICS, topics);
      // 台本と投稿記録も一緒に残す（途中で止まっても、次の実行が二重に上げないように）
      const extra = [PUBLISHED, path.resolve(storyPath), SEASONAL].map((p) => path.relative(REPO, p).replaceAll("\\", "/")).filter((r) => !r.startsWith(".."));
      git(["add", path.relative(REPO, TOPICS).replaceAll("\\", "/"), ...extra]);
      git(["commit", "-q", "-m", `chore: add neko-meme short ${rec.videoId} (${SID}) [skip ci]`]);
    }
    let ok = false;
    for (let i = 0; i < 4 && !ok; i++) {
      try { git(["push", "-q", "origin", "main"]); ok = true; } catch { git(["pull", "--rebase", "--autostash", "-q", "origin", "main"]); }
    }
    if (!ok) throw new Error("push が4回失敗");
    rec.repo = true; writeJson(PUBLISHED, pub); console.log("OK: used-topics.json");
  } catch (e) { console.error("used-topics.json の記録に失敗（あとで同じコマンドでやり直せます）:", e.message); }
}

// ---- 4. 管理シート（TACグループタブ、B〜J列。A列は触らない） ----
if (!rec.sheet && TARGET === "main") {
  try {
    const tags = ["猫ミーム", "動物ミーム", ...(up.tags ?? [])].slice(0, 15);
    console.log("OK: 投稿動画一覧シート", await upsertMainSheet({ videoId: rec.videoId, date: rec.publishAt, status: rec.hold ? "非公開" : "公開予約", title: rec.title, description, tags, replaceVideoId: Object.entries(readJson(PUBLISHED, {})).filter(([k, r]) => k.startsWith(`${story.id}@`) && r.replaced).sort((x, y) => String(x[1].replacedAt ?? "").localeCompare(String(y[1].replacedAt ?? ""))).at(-1)?.[1].videoId }));
    rec.sheet = true; rec.sheetStatus = rec.hold ? "非公開" : "公開予約"; writeJson(PUBLISHED, pub);
  } catch (e) { console.error("投稿動画一覧シートの記入に失敗（あとで同じコマンドでやり直せます）:", e.message); }
}
if (!rec.sheet) {
  try {
    const sheets = sheetsClient();
    const col = await sheets.spreadsheets.values.get({ spreadsheetId: SPREADSHEET_ID, range: `${SHEET_NAME}!F:I` });
    const vals = col.data.values ?? [];
    if (!vals.some((r) => (r[3] ?? "").includes(rec.videoId))) {
      let last = 1;
      vals.forEach((r, i) => { if (r?.[0]?.trim()) last = i + 1; });
      const row = ["ショート", "予約済み", "猫ミーム", jstLabel(rec.publishAt), rec.title, description, hashtags.join(" "),
                   `https://youtube.com/shorts/${rec.videoId}`, "猫ミーム（ナレーションなし）。フィード向けにタイトル冒頭へ話の中身、#猫ミーム と話題のタグ"];
      await sheets.spreadsheets.values.update({ spreadsheetId: SPREADSHEET_ID, range: `${SHEET_NAME}!B${last + 1}:J${last + 1}`,
                                                valueInputOption: "USER_ENTERED", requestBody: { values: [row] } });
      console.log(`OK: 管理シート ${last + 1}行目`);
    }
    rec.sheet = true; writeJson(PUBLISHED, pub);
  } catch (e) { console.error("管理シートの記入に失敗（あとで同じコマンドでやり直せます）:", e.message); }
}

// ---- 5. 再生リスト「shorts動画」に入れる（2026-12-23 ユーザー指示。差し替えた旧版があれば外す。失敗しても毎日の playlist.mjs が入れ直す） ----
if (TARGET === "main") {
  try { await syncShortsPlaylist(youtube); }
  catch (e) { console.error("再生リストへの追加に失敗（node publish/playlist.mjs でやり直せます）:", e.message); }
}

console.log(rec.thumb && rec.repo && rec.sheet ? `完了: ${SID} → ${rec.videoId}（${rec.hold ? "非公開でストック・予定 " : ""}${jstLabel(rec.publishAt)}${rec.hold ? "" : " 公開"}）` : `一部未完了: ${SID}`);
