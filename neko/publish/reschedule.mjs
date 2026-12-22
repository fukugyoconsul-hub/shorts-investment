// 公開予約中の動画の公開日を変える（上げ直さない）。YouTube・投稿記録・在庫・投稿動画一覧シートをそろえる
// 使い方: NEKO_CHANNEL=main node publish/reschedule.mjs <台本のid> <新しい枠のISO。例 2026-12-30T03:00:00.000Z> [--dry]
// 2026-12-23 ユーザー「すでに大晦日や正月分の動画がある場合は、それは通常日のストックに回してもOK」
import path from "node:path";
import { spawnSync } from "node:child_process";
import { ROOT, REPO, PUBLISHED, TOPICS, TARGET, MAIN_SHEET_ID, MAIN_SHEET_GID, readJson, writeJson, youtubeClient, mainSheetsClient, usedTopics, git, jstLabel } from "./common.mjs";
import { eventProblem } from "./events.mjs";

const [SID, slotRaw] = process.argv.slice(2);
const dry = process.argv.includes("--dry");
const fail = (m) => { console.error("止めました: " + m); process.exit(1); };
if (TARGET !== "main") fail("NEKO_CHANNEL=main で動かす");
const slot = new Date(slotRaw ?? "").toISOString();
const topics = usedTopics();
const pub = readJson(PUBLISHED, {});
const rec = pub[SID];
if (!rec) fail(`${SID} は投稿記録がありません`);
if (Math.min(new Date(slot), new Date(rec.publishAt)) < Date.now() + 30 * 60e3) fail("公開済みか、公開まで30分を切っています");
const clash = Object.entries(pub).find(([k, p]) => k !== SID && !p.replaced && !p.deletedAt && new Date(p.publishAt).getTime() === new Date(slot).getTime());
if (clash) fail(`${jstLabel(slot)} は ${clash[0]} が入っています`);
const story = readJson(path.join(ROOT, "stories", `${SID}.json`));
const why = eventProblem(story, slot); if (why) fail(why);

const { youtube } = await youtubeClient();
const get = async () => (await youtube.videos.list({ part: ["status"], id: [rec.videoId] })).data.items?.[0]?.status;
const st = await get();
if (st?.privacyStatus !== "private" || !st.publishAt) fail(`${rec.videoId} は公開予約中ではありません`);
console.log(`${SID} ${rec.videoId}: ${jstLabel(st.publishAt)} → ${jstLabel(slot)}`);
if (dry) process.exit(0);

const status = { privacyStatus: "private", publishAt: slot };
for (const k of ["embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia"]) if (st[k] !== undefined) status[k] = st[k];
await youtube.videos.update({ part: ["status"], requestBody: { id: rec.videoId, status } });
for (let k = 0; ; k++) {
  await new Promise((r) => setTimeout(r, 3000));
  const s = await get();
  if (s.privacyStatus === "private" && s.publishAt && new Date(s.publishAt).getTime() === new Date(slot).getTime()) break;
  if (k === 4) fail(`日時が変わりません（publishAt=${s.publishAt}）`);
}
console.log("OK: YouTube の公開日時");

rec.publishAt = slot; writeJson(PUBLISHED, pub);
for (const t of topics) if (t.videoId === rec.videoId) t.publishedAt = slot;
writeJson(TOPICS, topics);

// シート: B列（投稿日）を直し、新しい順の並びになる位置へ行ごと動かす
const sheets = mainSheetsClient();
const tab = (await sheets.spreadsheets.get({ spreadsheetId: MAIN_SHEET_ID, fields: "sheets.properties(sheetId,title)" })).data.sheets.find((s) => s.properties.sheetId === MAIN_SHEET_GID).properties.title;
const rows = (await sheets.spreadsheets.values.get({ spreadsheetId: MAIN_SHEET_ID, range: `'${tab}'!A2:E` })).data.values ?? [];
const i = rows.findIndex((r) => (r[4] ?? "").includes(rec.videoId));
if (i < 0) console.error("シートに行がありません（sync_main_sheet.mjs で直す）");
else {
  const day = jstLabel(slot).split(" ")[0];
  await sheets.spreadsheets.values.update({ spreadsheetId: MAIN_SHEET_ID, range: `'${tab}'!B${i + 2}`, valueInputOption: "USER_ENTERED", requestBody: { values: [[day]] } });
  const t = (s) => { const m = String(s ?? "").match(/(\d{4})\/(\d{1,2})\/(\d{1,2})/); return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : 0; };
  const rest = rows.filter((_, k) => k !== i);
  let to = rest.findIndex((r) => t(r[1]) <= t(day)); if (to < 0) to = rest.length;
  if (to !== i) await sheets.spreadsheets.batchUpdate({ spreadsheetId: MAIN_SHEET_ID, requestBody: { requests: [{ moveDimension: {
    source: { sheetId: MAIN_SHEET_GID, dimension: "ROWS", startIndex: i + 1, endIndex: i + 2 }, destinationIndex: (to > i ? to + 1 : to) + 1 } }] } });
  console.log(`OK: シート ${i + 2}行目 → ${to + 2}行目（${day}）`);
}

const rel = [PUBLISHED, TOPICS].map((p) => path.relative(REPO, p).replaceAll("\\", "/"));
git(["add", ...rel]);
if (spawnSync("git", ["diff", "--staged", "--quiet"], { cwd: REPO }).status !== 0) {
  git(["commit", "-q", "-m", `chore: move ${rec.videoId} (${SID}) to ${slot.slice(0, 10)} [skip ci]`]);
  for (let k = 0; k < 4; k++) { try { git(["push", "-q", "origin", "main"]); break; } catch { git(["pull", "--rebase", "--autostash", "-q", "origin", "main"]); } }
}
console.log(`完了: ${SID} → ${jstLabel(slot)}`);
