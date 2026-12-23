import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(__dirname, "..");

const logPath = path.join(root, "pipeline.log");
const MAX_ATTEMPTS = 10;

// 「バッファ方式」の設定: 常にSTOCK_DAYS日分・1日あたりSLOT_HOURS_UTC.length本の
// 予約投稿をストックしておく。実際の公開時刻はYouTube側のpublishAtが正確に守るため、
// このパイプラインの実行タイミングが多少ズレても投稿の公開時刻には影響しない。
const STOCK_DAYS = 3;
// 投稿枠: JST 8:00 / JST 16:00。UTC換算すると 23:00(前日) / 07:00 になる。
// (JST = UTC+9のため、08:00 JST = 23:00 UTC 前日、16:00 JST = 07:00 UTC 同日)
const SLOT_HOURS_UTC = [23, 7];
const STOCK_SLOTS = STOCK_DAYS * SLOT_HOURS_UTC.length;
const MAX_NEW_PER_RUN = 3; // 1回の実行で作りすぎないための上限

function log(message) {
  const line = `[${new Date().toISOString()}] ${message}`;
  console.log(line);
  fs.appendFileSync(logPath, line + "\n");
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// 1〜3分のランダムな待ち時間(同じ待ち時間で連続失敗するのを避けるため)
function randomWaitMs() {
  return (60 + Math.floor(Math.random() * 120)) * 1000;
}

function runOnce(scriptName, envOverrides = {}) {
  const result = spawnSync("node", [path.join(root, "scripts", scriptName)], {
    cwd: root,
    encoding: "utf-8",
    env: { ...process.env, ...envOverrides },
  });
  if (result.stdout) fs.appendFileSync(logPath, result.stdout);
  if (result.stderr) fs.appendFileSync(logPath, result.stderr);
  return result;
}

function runRenderOnce() {
  const result = spawnSync(
    "npx",
    ["remotion", "render", "ShortsVideo", "out/final.mp4", "--crf=18"],
    { cwd: root, encoding: "utf-8", shell: true }
  );
  if (result.stdout) fs.appendFileSync(logPath, result.stdout);
  if (result.stderr) fs.appendFileSync(logPath, result.stderr);
  return result;
}

// 生成・投稿・シート記入などの重要な工程は、失敗しても1〜3分待って最大10回まで再試行する
async function runWithRetry(label, runFn) {
  for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
    log(`開始(${attempt}/${MAX_ATTEMPTS}回目): ${label}`);
    const result = runFn();
    if (result.status === 0) {
      log(`完了: ${label}`);
      return;
    }
    log(`失敗(${attempt}/${MAX_ATTEMPTS}回目): ${label} (exit code ${result.status})`);
    if (attempt < MAX_ATTEMPTS) {
      const waitMs = randomWaitMs();
      log(`${Math.round(waitMs / 1000)}秒待って再試行します...`);
      await sleep(waitMs);
    }
  }
  throw new Error(`${label} が${MAX_ATTEMPTS}回試行しても失敗しました`);
}

function runNodeSoft(scriptName) {
  log(`開始(失敗しても継続): ${scriptName}`);
  const result = runOnce(scriptName);
  if (result.status !== 0) {
    log(`警告: ${scriptName} が失敗しましたが、パイプラインは継続します (exit code ${result.status})`);
  } else {
    log(`完了: ${scriptName}`);
  }
}

// 今から先の投稿枠(JST 8:00 / 16:00)を、count個ぶん古い順に列挙する。
// takenIsoSetに含まれる(=既に使用済みの)日時は除外する。
// (以前は「使用済み件数ぶん先頭からスキップする」件数ベースの方式だったが、
// 途中に欠番(過去の失敗分)や重複があると誤った枠を割り当ててしまう不具合があったため、
// 実際の使用状況を1件ずつ照合する方式に変更した)
function computeUpcomingSlots(now, count, takenIsoSet) {
  const slots = [];
  let dayOffset = 0;
  while (slots.length < count && dayOffset < 60) {
    const baseUTC = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + dayOffset);
    for (const h of SLOT_HOURS_UTC) {
      const slot = new Date(baseUTC + h * 3600 * 1000);
      if (slot.getTime() > now.getTime() && !takenIsoSet.has(slot.toISOString())) {
        slots.push(slot);
      }
    }
    dayOffset++;
  }
  slots.sort((a, b) => a - b);
  return slots.slice(0, count);
}

log("========== パイプライン開始(バッファチェック) ==========");

// 2026-12-17 猫ミームショートに切り替え(ユーザー指示「猫ミーム統一で自動運用」)。
// 猫ミームはローカルPC(C:\video-projects\neko-meme-shorts)で作って予約投稿し、used-topics.jsonにstyle:"neko"で記録する。
// content/production-mode.json の mode が "neko-local" の間は、ここで旧形式(ナレーション解説)の動画を作らない。
// 元に戻すときは mode を "cloud" にする。
// mode が "paused" の間はTACグループの自動運用そのものを停止中(2026-12-23 ユーザー指示)。
{
  const modePath = path.join(root, "content", "production-mode.json");
  const mode = fs.existsSync(modePath) ? JSON.parse(fs.readFileSync(modePath, "utf-8")).mode : "cloud";
  if (mode === "paused") {
    log("TACグループの自動運用は停止中のため、動画を作りません(content/production-mode.json)");
    process.exit(0);
  }
  if (String(mode).startsWith("neko")) {
    log(`猫ミームショートに切り替え済み(${mode})のため、ここでは旧形式の動画を作りません(content/production-mode.json)`);
    process.exit(0);
  }
}

// 最初に、認証トークンが正しいチャンネル(@tac_group)に紐づいているかを確認する。
// 違うチャンネルなら何も作らずに止めてシートに報告する(誤チャンネル投稿事故の再発防止)。
// 通信エラー等の一時的な失敗は数回やり直す。
{
  let result;
  for (let attempt = 1; attempt <= 3; attempt++) {
    result = runOnce("verify-channel.mjs");
    if (result.status === 0 || result.status === 2) break;
    await sleep(30000);
  }
  if (result.status !== 0) {
    const reason =
      result.status === 2
        ? "認証トークンが正しいチャンネル(@tac_group)に紐づいていないため、動画の作成・投稿を止めました。YouTubeの再認証が必要です"
        : "投稿先チャンネルの確認に失敗したため、動画の作成・投稿を止めました(次回の実行で再確認します)";
    log(`${reason}: ${(result.stderr || "").trim()}`);
    spawnSync(
      "node",
      [path.join(root, "scripts", "report-status.mjs"), "エラー", `${reason}。${(result.stderr || "").trim()}`, "(投稿先チャンネル確認エラー)"],
      { cwd: root, encoding: "utf-8" }
    );
    process.exit(1);
  }
  log((result.stdout || "").trim());
}

const usedTopicsPath = path.join(root, "content", "used-topics.json");
const usedTopics = JSON.parse(fs.readFileSync(usedTopicsPath, "utf-8"));
const now = new Date();

// used-topics.jsonのpublishedAtが未来の日時になっているもの = まだ公開されていない予約済み動画
const takenIsoSet = new Set(
  usedTopics
    .filter((t) => t.publishedAt && new Date(t.publishedAt).getTime() > now.getTime())
    .map((t) => new Date(t.publishedAt).toISOString())
);
const futureQueuedCount = takenIsoSet.size;

// 手動実行時だけ、目標在庫にさらに上乗せして作る本数を指定できる(動作確認・臨時の補填用)
const EXTRA_VIDEOS = Number(process.env.EXTRA_VIDEOS) || 0;
const neededCount = Math.max(0, STOCK_SLOTS + EXTRA_VIDEOS - futureQueuedCount);
const slotsToFill = computeUpcomingSlots(now, Math.min(neededCount, MAX_NEW_PER_RUN), takenIsoSet);

log(
  `現在の予約済み本数: ${futureQueuedCount}本 / 目標: ${STOCK_SLOTS}本(${STOCK_DAYS}日分・1日${SLOT_HOURS_UTC.length}本) → 今回作成: ${slotsToFill.length}本`
);

for (const slot of slotsToFill) {
  const slotIso = slot.toISOString();
  log(`----- 予約枠 ${slotIso} 用の動画を作成します -----`);
  // generate-script.mjsが今回まだ何も書き込んでいない状態にしておく。こうしないと、
  // 万一今回の生成が失敗した際にreport-status.mjsが前回成功時の古いlatest-script.jsonを
  // 読んでしまい、実際とは無関係なタイトル・ジャンルがエラー行に誤表示されてしまう
  fs.writeFileSync(path.join(root, "content", "latest-script.json"), "{}");
  try {
    runNodeSoft("fetch-market-data.mjs");
    runNodeSoft("fetch-news.mjs");
    await runWithRetry("generate-script.mjs", () => runOnce("generate-script.mjs"));
    runNodeSoft("match-main-video.mjs");
    await runWithRetry("generate-tts.mjs", () => runOnce("generate-tts.mjs"));
    await runWithRetry("auto-fetch-bg.mjs", () => runOnce("auto-fetch-bg.mjs"));
    await runWithRetry("select-bgm.mjs", () => runOnce("select-bgm.mjs"));
    await runWithRetry("write-segments.mjs", () => runOnce("write-segments.mjs"));
    await runWithRetry("write-chart.mjs", () => runOnce("write-chart.mjs"));
    await runWithRetry("write-first-card.mjs", () =>
      runOnce("write-first-card.mjs", { TARGET_PUBLISH_AT: slotIso })
    );
    await runWithRetry("write-description.mjs", () => runOnce("write-description.mjs"));
    await runWithRetry("remotion render", runRenderOnce);
    await runWithRetry("youtube-upload.mjs", () =>
      runOnce("youtube-upload.mjs", { TARGET_PUBLISH_AT: slotIso })
    );
    runNodeSoft("set-thumbnail.mjs");
    runNodeSoft("tiktok-upload.mjs");
    await runWithRetry("append-sheet.mjs", () => runOnce("append-sheet.mjs"));
    log(`----- 予約枠 ${slotIso} 完了 -----`);
  } catch (err) {
    log(`予約枠 ${slotIso} の作成に失敗しました: ${err.message}`);
    const report = spawnSync(
      "node",
      [
        path.join(root, "scripts", "report-status.mjs"),
        "エラー",
        `予約枠(${slotIso})の動画作成に失敗しました: ${err.message}`,
      ],
      { cwd: root, encoding: "utf-8" }
    );
    if (report.stdout) fs.appendFileSync(logPath, report.stdout);
    if (report.stderr) fs.appendFileSync(logPath, report.stderr);
    // このスロットの失敗で全体を止めない。バッファに余裕があるため次回実行時に再試行される。
  }
}

log("========== パイプライン終了 ==========");
