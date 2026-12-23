// 横動画の切り抜きショートをメインチャンネルに予約投稿する（サムネイル・再生リスト・投稿動画一覧シート・記録まで）
// 使い方: NEKO_CHANNEL=main node publish/clip.mjs <設定.json> [--dry]
//   設定: {id, video, thumb, slot, title, hook, note?, longId, longTitle, credits?, hashtags, tags}
//   ・同じ id は2回上げない。途中で止まったら同じコマンドで残りだけやり直す
//   ・「関連動画」（左下の本編ボタン）は API に項目が無いので、上げたあと Studio で longId を設定し、published-clips.json の related を true にする
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { ROOT, TARGET, readJson, writeJson, youtubeClient, jstLabel } from "./common.mjs";
import { upsertMainSheet } from "./mainsheet.mjs";
import { SHORTS_PLAYLIST } from "./playlist.mjs";
export const CLIPS = path.join(ROOT, "publish", "published-clips.json");
const fail = (m) => { console.error("止めました: " + m); process.exit(1); };
if (TARGET !== "main") fail("NEKO_CHANNEL=main を付ける");
const c = readJson(path.resolve(process.argv[2])); const dry = process.argv.includes("--dry");
const TPL = c.template ?? "C:/Users/tomoa/Dropbox/claude-file-dropbox/tac-product-launch/youtube-seo/description-template.md";
// 固定部分は概要欄のフォーマットの正本から取る（【目次】は無いので外す。末尾の例のハッシュタグは差し替える）
const block = fs.readFileSync(TPL, "utf-8").replaceAll("\r", "").match(/## フォーマット\n+```text\n([\s\S]*?)```/)[1];
const fixed = block.slice(block.indexOf("〜〜〜")).trimEnd().replace(/\n#[^\n]*$/, "").trimEnd();
if (!fixed.includes("ショート動画＆ツール開発担当") || !fixed.includes("【免責】")) fail("概要欄の固定部分が読めません");
const description = [c.hook, ...(c.note ? ["", c.note] : []), "", "▼ 続きは本編で！（画面左下のボタンからも見られます）", c.longTitle, `https://youtu.be/${c.longId}`,
  ...(c.credits?.length ? ["", ...c.credits] : []), "", fixed, "", c.hashtags.join("　")].join("\n");
const pub = readJson(CLIPS, {}); let rec = pub[c.id];
if (!rec) {
  if (new Date(c.slot).getTime() < Date.now() + 30 * 60e3) fail("予約の日時が近すぎるか過去です: " + c.slot);
  for (const f of [c.video, c.thumb]) if (!fs.existsSync(f)) fail("ファイルがありません: " + f);
  if ([...c.title].length > 100 || /[<>]/.test(c.title + description) || Buffer.byteLength(description) > 5000) fail("題名か概要欄が長すぎるか、使えない文字があります");
  if (/第\s*[0-9０-９一二三四五六七八九十]+\s*弾/.test(c.title)) fail("「第○弾」は入れない");
}
console.log(jstLabel(c.slot), c.title, `概要欄 ${Buffer.byteLength(description)}バイト`);
if (dry) { console.log(description); process.exit(0); }
const { youtube } = await youtubeClient();
if (!rec) {
  const res = await youtube.videos.insert({ part: ["snippet", "status"], requestBody: {
    snippet: { title: c.title, description, tags: c.tags, categoryId: "27", defaultLanguage: "ja", defaultAudioLanguage: "ja" },
    status: { privacyStatus: "private", publishAt: c.slot, selfDeclaredMadeForKids: false } }, media: { body: fs.createReadStream(c.video) } });
  rec = pub[c.id] = { videoId: res.data.id, publishAt: c.slot, title: c.title, longId: c.longId, related: false, uploadedAt: new Date().toISOString() };
  writeJson(CLIPS, pub); console.log("OK: https://youtube.com/shorts/" + rec.videoId);
}
const step = async (k, name, fn) => { if (rec[k]) return; try { const r = await fn(); rec[k] = true; writeJson(CLIPS, pub); console.log("OK:", name, r ?? ""); } catch (e) { console.error(name + "に失敗（同じコマンドでやり直せます）:", e.message); } };
await step("thumb", "サムネイル", async () => {
  const jpg = c.thumb.replace(/\.png$/, ".jpg"); const r = spawnSync("python", ["-c", "import sys; from PIL import Image; Image.open(sys.argv[1]).convert('RGB').save(sys.argv[2], quality=90)", c.thumb, jpg], { encoding: "utf-8" });
  if (r.status) throw new Error(r.stderr); await youtube.thumbnails.set({ videoId: rec.videoId, media: { mimeType: "image/jpeg", body: fs.createReadStream(jpg) } }); });
await step("playlist", "再生リスト「shorts動画」", async () => { await youtube.playlistItems.insert({ part: ["snippet"], requestBody: { snippet: { playlistId: SHORTS_PLAYLIST, resourceId: { kind: "youtube#video", videoId: rec.videoId } } } }); });
await step("sheet", "投稿動画一覧シート", async () => { const r = await upsertMainSheet({ videoId: rec.videoId, date: c.slot, status: "公開予約", title: c.title, description, tags: c.tags }); rec.sheetStatus = "公開予約"; return r; });
console.log(rec.thumb && rec.playlist && rec.sheet ? "完了（残り: Studio で関連動画を設定）" : "一部未完了");
