// 予約済み（まだ公開前）の猫ミームの概要欄を、いまの台本の内容（publish/describe.mjs）に書き直す。公開済みの動画は変えない
// 使い方: NEKO_CHANNEL=main node publish/redescribe.mjs <台本id> [<台本id> ...] [--dry]
import path from "node:path";
import { ROOT, TARGET, PUBLISHED, readJson, youtubeClient, jstLabel } from "./common.mjs";
import { upsertMainSheet } from "./mainsheet.mjs";
import { describe } from "./describe.mjs";
if (TARGET !== "main") { console.error("止めました: NEKO_CHANNEL=main を付ける"); process.exit(1); }
const dry = process.argv.includes("--dry"); const ids = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const pub = readJson(PUBLISHED, {}); const { youtube } = await youtubeClient(); let bad = 0;
for (const id of ids) {
  try {
    const rec = pub[id]; const story = readJson(path.join(ROOT, "stories", `${id}.json`)); const description = describe(story);
    const get = async () => (await youtube.videos.list({ part: ["snippet", "status"], id: [rec.videoId] })).data.items?.[0];
    const v = await get(); if (!v) throw new Error("動画が見つかりません");
    if (v.status.privacyStatus !== "private" || !v.status.publishAt) { console.log(id, "公開済みか予約なしなので変えません"); continue; }
    if (dry) { console.log(`--- ${id} ${jstLabel(v.status.publishAt)}\n${description}`); continue; }
    if (v.snippet.description !== description) {
      const s = v.snippet;
      await youtube.videos.update({ part: ["snippet"], requestBody: { id: rec.videoId, snippet: { title: s.title, description, tags: s.tags, categoryId: s.categoryId, defaultLanguage: s.defaultLanguage, defaultAudioLanguage: s.defaultAudioLanguage } } });
    }
    let w = await get(); for (let i = 0; i < 5 && w.snippet.description !== description; i++) { await new Promise((r) => setTimeout(r, 3000)); w = await get(); } // 書き直しが読み返しに出るまで数秒遅れることがある
    if (w.snippet.description !== description || w.status.publishAt !== v.status.publishAt || w.snippet.title !== v.snippet.title) throw new Error("書き直したあとの内容が合いません");
    console.log("OK:", id, jstLabel(w.status.publishAt), await upsertMainSheet({ videoId: rec.videoId, date: rec.publishAt, status: "公開予約", title: v.snippet.title, description, tags: v.snippet.tags }));
  } catch (e) { bad++; console.error("失敗:", id, e.message); }
}
process.exit(bad ? 1 : 0);
