// 予約済み（非公開＋公開予約）の動画の公開日時を付け替える。YouTube・管理シートE列・used-topics.json・published.json をそろえて直す
// 使い方: node publish/reschedule.mjs <videoId>=<ISO> [<videoId>=<ISO> ...] [--dry]
import path from "node:path";
import { youtubeClient, sheetsClient, usedTopics, git, jstLabel, readJson, writeJson, REPO, PUBLISHED, SPREADSHEET_ID, SHEET_NAME } from "./common.mjs";

const dry = process.argv.includes("--dry");
const pairs = process.argv.slice(2).filter((a) => a.includes("=")).map((a) => {
  const [id, iso] = a.split("=");
  return { id, at: new Date(iso).toISOString() };
});
if (!pairs.length) throw new Error("videoId=ISO を1つ以上指定してください");
for (const p of pairs) {
  if (new Date(p.at).getTime() < Date.now() + 30 * 60e3) throw new Error(`${p.id}: 新しい日時 ${jstLabel(p.at)} が近すぎます（30分以上先に）`);
}

const { youtube } = await youtubeClient();
const res = await youtube.videos.list({ part: ["status", "snippet"], id: pairs.map((p) => p.id) });
const byId = new Map(res.data.items.map((v) => [v.id, v]));
for (const p of pairs) {
  const v = byId.get(p.id);
  if (!v) throw new Error(`${p.id}: 動画が見つかりません`);
  if (v.status.privacyStatus !== "private" || !v.status.publishAt) throw new Error(`${p.id}: 公開予約中ではありません（${v.status.privacyStatus}）。公開済みは付け替えできません`);
  console.log(`${p.id} ${jstLabel(v.status.publishAt)} → ${jstLabel(p.at)}  ${v.snippet.title}`);
}
if (dry) process.exit(0);

// 1) YouTube
for (const p of pairs) {
  const s = byId.get(p.id).status;
  const status = { privacyStatus: "private", publishAt: p.at };
  for (const k of ["embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia"]) if (s[k] !== undefined) status[k] = s[k];
  await youtube.videos.update({ part: ["status"], requestBody: { id: p.id, status } });
}
// 直後の読み直しは古い値が返ることがあるので、少し待って3回まで確かめる
for (let k = 0; ; k++) {
  await new Promise((r) => setTimeout(r, 3000));
  const check = await youtube.videos.list({ part: ["status"], id: pairs.map((p) => p.id) });
  const bad = check.data.items.filter((v) => new Date(v.status.publishAt).toISOString() !== pairs.find((p) => p.id === v.id).at);
  if (!bad.length) break;
  if (k === 2) throw new Error(`YouTube の予約日時が変わっていません: ${bad.map((v) => `${v.id}=${v.status.publishAt}`).join(", ")}`);
}
console.log("YouTube: 付け替え完了");

// 2) 管理シート E列（クラウドの公開確認がこの日時を見る）
const sheets = sheetsClient();
const rows = (await sheets.spreadsheets.values.get({ spreadsheetId: SPREADSHEET_ID, range: `${SHEET_NAME}!A2:K` })).data.values ?? [];
for (const p of pairs) {
  const i = rows.findIndex((r) => (r[8] ?? "").includes(p.id));
  if (i < 0) { console.log(`シート: ${p.id} の行がありません（飛ばします）`); continue; }
  await sheets.spreadsheets.values.update({
    spreadsheetId: SPREADSHEET_ID, range: `${SHEET_NAME}!E${i + 2}`, valueInputOption: "USER_ENTERED",
    requestBody: { values: [[jstLabel(p.at)]] },
  });
}
console.log("シート: E列を更新");

// 3) used-topics.json（クラウドの在庫の正本）
const topics = usedTopics();
let n = 0;
for (const p of pairs) {
  const t = topics.find((x) => x.videoId === p.id);
  if (t) { t.publishedAt = p.at; n++; }
}
writeJson(path.join(REPO, "content", "used-topics.json"), topics);
git(["add", "content/used-topics.json"]);
git(["commit", "-q", "-m", `chore: reschedule ${n} shorts (neko daily + old style 1/day) [skip ci]`]);
for (let k = 0; k < 3; k++) {
  try { git(["push", "-q", "origin", "main"]); break; } catch (e) {
    if (k === 2) throw e;
    git(["pull", "--rebase", "-q", "origin", "main"]);
  }
}
console.log(`used-topics.json: ${n}件を更新して push`);

// 4) published.json（猫ミームの記録）
const pub = readJson(PUBLISHED, {});
for (const rec of Object.values(pub)) {
  const p = pairs.find((x) => x.id === rec.videoId);
  if (p) rec.publishAt = p.at;
}
writeJson(PUBLISHED, pub);
console.log("published.json: 更新");
