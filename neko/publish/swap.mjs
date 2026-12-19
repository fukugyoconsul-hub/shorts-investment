// 公開予約中の動画を、作り直した版に差し替える（同じ公開日時に上げ直す）。古い動画は消さずに「非公開（予約なし）」で残す
// 使い方: node publish/swap.mjs stories/<id>.json [--dry]
//   ・stories/<id>.json は作り直した台本（qa.ok が true）。renders/<id>.mp4 と renders/<id>_thumbnail.png を先に作っておく
//   ・古い動画が公開済み、または公開まで30分を切っていたら止める（公開済みは差し替えない）
//   ・途中で止まったら同じコマンドでやり直せる（済んだ手順は飛ばす）
// 2026-12-18 ユーザー了承「PDCAを回して動画を改善したうえで予約投稿し」（予約中の 003〜008 を約60秒の新しい版に差し替え）
import path from "node:path";
import { spawnSync } from "node:child_process";
import { youtubeClient, sheetsClient, usedTopics, git, jstLabel, readJson, writeJson, REPO, PUBLISHED, SPREADSHEET_ID, SHEET_NAME, TOPICS, TARGET } from "./common.mjs";

const storyPath = path.resolve(process.argv[2]);
const dry = process.argv.includes("--dry");
const story = readJson(storyPath);
const SID = story.id;
const fail = (m) => { console.error("止めました: " + m); process.exit(1); };
const pushRepo = (msg, files) => {
  git(["add", ...files]);
  if (spawnSync("git", ["diff", "--staged", "--quiet"], { cwd: REPO }).status === 0) return;
  git(["commit", "-q", "-m", msg]);
  for (let k = 0; k < 4; k++) {
    try { git(["push", "-q", "origin", "main"]); return; } catch { git(["pull", "--rebase", "--autostash", "-q", "origin", "main"]); }
  }
  throw new Error("push が4回失敗");
};

let pub = readJson(PUBLISHED, {});
// 旧版の記録（${SID}@<旧ID>・replaced）のうち、いちばん新しいもの。同じ台本を2回以上差し替えると複数ある（2026-12-19）
const latestReplaced = (p) => Object.keys(p).filter((k) => k.startsWith(`${SID}@`) && p[k].replaced)
  .sort((x, y) => String(p[x].replacedAt ?? "").localeCompare(String(p[y].replacedAt ?? ""))).at(-1);
// いま予約中の版（pub[SID]）があれば新しい差し替え。なければ、前回の差し替えが上げる前に止まったので続きから
const oldKey = pub[SID] ? undefined : latestReplaced(pub);

if (!oldKey) {
  // ---- 1. 古い動画の予約を外す（非公開のまま残す） ----
  const rec = pub[SID];
  if (!rec) fail(`${SID} は投稿記録がありません（差し替えではなく publish.mjs で上げる）`);
  if (!story.qa?.ok) fail("台本の qa.ok が true ではありません");
  const slot = rec.publishAt;
  if (new Date(slot).getTime() < Date.now() + 30 * 60e3) fail(`公開まで30分を切っているか公開済みです（${jstLabel(slot)}）`);
  const { youtube } = await youtubeClient();
  const v = (await youtube.videos.list({ part: ["status", "snippet"], id: [rec.videoId] })).data.items?.[0];
  if (!v) fail(`${rec.videoId} が見つかりません`);
  if (v.status.privacyStatus !== "private" || !v.status.publishAt) fail(`${rec.videoId} は公開予約中ではありません（${v.status.privacyStatus}）`);
  console.log(`差し替え: ${SID} ${rec.videoId}（${jstLabel(slot)}）→ 新しい版を同じ日時に`);
  if (dry) process.exit(0);

  const status = { privacyStatus: "private" };
  for (const k of ["embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia"]) if (v.status[k] !== undefined) status[k] = v.status[k];
  await youtube.videos.update({ part: ["status"], requestBody: { id: rec.videoId, status } });
  for (let k = 0; ; k++) {
    await new Promise((r) => setTimeout(r, 3000));
    const s = (await youtube.videos.list({ part: ["status"], id: [rec.videoId] })).data.items[0].status;
    if (!s.publishAt && s.privacyStatus === "private") break;
    if (k === 4) fail(`${rec.videoId} の予約が外れません（publishAt=${s.publishAt}）`);
  }
  console.log(`OK: 旧版 ${rec.videoId} の予約を外した（非公開のまま残す）`);

  // ---- 2. 管理シート: 旧版の行を「差し替え済み」にする（公開確認の対象から外す） ----
  if (TARGET !== "main") {
  const sheets = sheetsClient();
  const rows = (await sheets.spreadsheets.values.get({ spreadsheetId: SPREADSHEET_ID, range: `${SHEET_NAME}!A2:K` })).data.values ?? [];
  const i = rows.findIndex((r) => (r[8] ?? "").includes(rec.videoId));
  if (i >= 0) {
    await sheets.spreadsheets.values.update({ spreadsheetId: SPREADSHEET_ID, range: `${SHEET_NAME}!C${i + 2}`, valueInputOption: "USER_ENTERED",
                                              requestBody: { values: [["差し替え済み（旧版・非公開）"]] } });
    console.log(`OK: 管理シート ${i + 2}行目を差し替え済みに`);
  } else console.log("管理シート: 旧版の行がありません（飛ばします）");
  }

  // ---- 3. 在庫（used-topics.json）から旧版を外し、投稿記録を付け替える ----
  const topics = usedTopics().filter((t) => t.videoId !== rec.videoId);
  writeJson(TOPICS, topics);
  pub = readJson(PUBLISHED, {});
  pub[`${SID}@${rec.videoId}`] = { ...rec, replaced: true, replacedAt: new Date().toISOString(), slot };
  delete pub[SID];
  writeJson(PUBLISHED, pub);
  pushRepo(`chore: unschedule ${rec.videoId} (${SID}) to swap in the new version [skip ci]`,
           [path.relative(REPO, TOPICS).replaceAll("\\", "/"), path.relative(REPO, PUBLISHED).replaceAll("\\", "/")]);
  console.log("OK: 在庫と投稿記録から旧版を外した");
}

// ---- 4. 新しい版を同じ日時に上げる（途中からのやり直しにも対応） ----
pub = readJson(PUBLISHED, {});
const key = latestReplaced(pub);
const slot = pub[key].slot;
const args = ["publish/publish.mjs", storyPath, ...(pub[SID] ? [] : ["--slot", slot])];
const r = spawnSync("node", args, { stdio: "inherit", cwd: path.resolve(path.dirname(PUBLISHED), "..") });
if (r.status) process.exit(r.status);
pub = readJson(PUBLISHED, {});
if (pub[SID] && !pub[SID].swapOf) { pub[SID].swapOf = pub[key].videoId; writeJson(PUBLISHED, pub); }
