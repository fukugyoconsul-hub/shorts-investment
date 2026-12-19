// hold（予約せず非公開でストック）にしていた動画を予約する。予定の枠が近すぎる・過ぎていたら次の空き枠へ
// 使い方: NEKO_CHANNEL=main node publish/schedule_held.mjs（記録の保存は呼んだ側で）
import { youtubeClient, readJson, writeJson, PUBLISHED, TOPICS, usedTopics, freeSlots, jstLabel } from "./common.mjs";
import { upsertMainSheet } from "./mainsheet.mjs";
const pub = readJson(PUBLISHED, {});
const held = Object.entries(pub).filter(([, r]) => r.hold && r.videoId && !r.deleted).sort((a, b) => Date.parse(a[1].publishAt) - Date.parse(b[1].publishAt));
if (!held.length) { console.log("予約待ちのストックはありません"); process.exit(0); }
const { youtube } = await youtubeClient();
const topics = usedTopics();
for (const [sid, rec] of held) {
  let slot = rec.publishAt;
  if (!slot || Date.parse(slot) < Date.now() + 2 * 3600e3) slot = freeSlots(topics.filter((t) => t.videoId !== rec.videoId), 1)[0];
  const v = (await youtube.videos.list({ part: ["status", "snippet"], id: [rec.videoId] })).data.items?.[0];
  if (!v) { console.log("YouTube に見つかりません:", sid, rec.videoId); continue; }
  const status = { privacyStatus: "private", publishAt: slot };
  for (const k of ["embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia"]) if (v.status[k] !== undefined) status[k] = v.status[k];
  await youtube.videos.update({ part: ["status"], requestBody: { id: rec.videoId, status } });
  let ok = false;
  for (let k = 0; k < 5 && !ok; k++) { await new Promise((r) => setTimeout(r, 3000)); ok = !!(await youtube.videos.list({ part: ["status"], id: [rec.videoId] })).data.items[0].status.publishAt; }
  if (!ok) { console.log("予約が反映されません:", sid, rec.videoId); continue; }
  rec.publishAt = slot; delete rec.hold; rec.scheduledAt = new Date().toISOString();
  const t = topics.find((x) => x.videoId === rec.videoId); if (t) { t.publishedAt = slot; delete t.hold; }
  const r = await upsertMainSheet({ videoId: rec.videoId, date: slot, status: "公開予約", title: v.snippet.title, description: v.snippet.description, tags: v.snippet.tags ?? [] });
  rec.sheetStatus = "公開予約";
  console.log(`予約: ${sid} ${rec.videoId} → ${jstLabel(slot)}（シート ${r}）`);
}
writeJson(PUBLISHED, pub); writeJson(TOPICS, topics);
