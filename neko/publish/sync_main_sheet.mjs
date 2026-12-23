// メインの猫ミームの公開状態を、投稿動画一覧シートのステータス列に反映する（毎日の実行の最初に。Claude は使わない）
import path from "node:path";
import { ROOT, youtubeClient, readJson, writeJson, PUBLISHED, TARGET } from "./common.mjs";
import { upsertMainSheet } from "./mainsheet.mjs";
if (TARGET !== "main") process.exit(0);
const pub = readJson(PUBLISHED, {});
const CLIPS = path.join(ROOT, "publish", "published-clips.json"); const clips = readJson(CLIPS, {});  // 横動画の切り抜き（2026-12-23）
const recs = [...Object.values(pub), ...Object.values(clips)].filter((r) => r.videoId && !r.deleted && !r.replaced);  // 差し替えた旧版はシートの行を新しい版に譲ったので見ない
if (!recs.length) process.exit(0);
const { youtube } = await youtubeClient();
const label = { public: "公開", unlisted: "限定公開", private: "非公開" };
let changed = 0;
for (let i = 0; i < recs.length; i += 50) {
  const items = (await youtube.videos.list({ part: ["status", "snippet"], id: recs.slice(i, i + 50).map((r) => r.videoId) })).data.items ?? [];
  for (const v of items) {
    const rec = recs.find((r) => r.videoId === v.id);
    // 予約中（非公開＋公開日時あり）は「公開予約」（2026-12-20 ユーザーが選択肢を追加）
    const st = v.status.privacyStatus === "private" && v.status.publishAt ? "公開予約" : (label[v.status.privacyStatus] ?? "その他");
    if (rec.sheetStatus === st) continue;
    console.log(v.id, st, await upsertMainSheet({ videoId: v.id, date: rec.publishAt, status: st, title: v.snippet.title,
      description: v.snippet.description, tags: v.snippet.tags ?? [] }));
    rec.sheetStatus = st; changed++;
  }
}
if (changed) { writeJson(PUBLISHED, pub); if (Object.keys(clips).length) writeJson(CLIPS, clips); }
