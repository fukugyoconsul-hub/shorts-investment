// 猫ミームショートの投稿まわりの共通部分
// 秘密情報（YouTubeの認証・シート用のサービスアカウント）は、TACグループ自動運用のフォルダにあるものをその場で読むだけ。コピーしない・書き換えない
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { google } from "googleapis";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
// 2026-12-17〜 クラウド（GitHub Actions）で動かす。neko/ はリポジトリ fukugyoconsul-hub/shorts-investment の中にある
export const REPO = path.resolve(ROOT, ".."); // リポジトリ直下（content/used-topics.json がある）
// 認証ファイル: クラウドはワークフローが GitHub Secrets からリポジトリ直下に書き出す。手元で動かすときは自動運用フォルダのもの
export const SECRETS = process.env.NEKO_SECRETS
  ?? (fs.existsSync(path.join(REPO, "client_secret.json")) ? REPO : "C:/Users/tomoa/OneDrive/ドキュメント/claude-file/shorts-investment");
export const CHANNEL_ID = "UC9nkp9qN8BBGejL-TppCy5w"; // TACグループ（@tac_group）
export const MAIN_CHANNEL_URL = "https://www.youtube.com/channel/UCpmL0HqTr-rqJSoSa6trPoQ";
export const SPREADSHEET_ID = "1oyuIHE27xiOGppc3QOdP7fA0pNczDI14MTb5wnDQq4c";
export const SHEET_NAME = "TACグループ";
export const SLOT_HOURS_JST = [8, 16]; // 投稿枠（これまでの自動運用と同じ）
export const PUBLISHED = path.join(ROOT, "publish", "published.json");

export function readJson(p, fallback) {
  return fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, "utf-8")) : fallback;
}
export function writeJson(p, v) {
  fs.writeFileSync(p, JSON.stringify(v, null, 2) + "\n");
}

export async function youtubeClient() {
  const { installed } = readJson(path.join(SECRETS, "client_secret.json"));
  const auth = new google.auth.OAuth2(installed.client_id, installed.client_secret);
  auth.setCredentials(readJson(path.join(SECRETS, "youtube-token.json")));
  const youtube = google.youtube({ version: "v3", auth });
  const ch = await youtube.channels.list({ part: ["snippet"], mine: true });
  const got = ch.data.items?.[0];
  if (got?.id !== CHANNEL_ID) {
    throw new Error(`認証のチャンネルが違います（${got?.snippet?.title ?? "不明"} ${got?.id ?? ""}）。投稿を止めました`);
  }
  return { youtube, auth };
}

export function sheetsClient() {
  const auth = new google.auth.GoogleAuth({
    keyFile: path.join(SECRETS, "service-account.json"),
    scopes: ["https://www.googleapis.com/auth/spreadsheets"],
  });
  return google.sheets({ version: "v4", auth });
}

export function git(args) {
  const r = spawnSync("git", args, { cwd: REPO, encoding: "utf-8" });
  if (r.status !== 0) throw new Error(`git ${args.join(" ")} 失敗: ${r.stderr}`);
  return r.stdout;
}

// クラウド側の used-topics.json（予約の在庫の正本）を最新にして読む
export function usedTopics({ pull = true } = {}) {
  if (pull) git(["pull", "--rebase", "--autostash", "-q", "origin", "main"]);
  return readJson(path.join(REPO, "content", "used-topics.json"), []);
}

// JST の日時表示（2026/12/20 08:00）
export function jstLabel(iso) {
  const j = new Date(new Date(iso).getTime() + 9 * 3600e3);
  return `${j.getUTCFullYear()}/${j.getUTCMonth() + 1}/${j.getUTCDate()} ${String(j.getUTCHours()).padStart(2, "0")}:${String(j.getUTCMinutes()).padStart(2, "0")}`;
}

// 空いている投稿枠を古い順に count 個（今から minLeadHours 時間より先だけ）
export function freeSlots(topics, count, minLeadHours = 2) {
  const now = Date.now();
  const taken = new Set(topics.filter((t) => t.publishedAt).map((t) => new Date(t.publishedAt).toISOString()));
  for (const p of Object.values(readJson(PUBLISHED, {}))) if (p.publishAt) taken.add(new Date(p.publishAt).toISOString());
  const out = [];
  for (let d = 0; d < 60 && out.length < count; d++) {
    const base = new Date(now + 9 * 3600e3);
    const y = base.getUTCFullYear(), m = base.getUTCMonth(), day = base.getUTCDate() + d;
    for (const h of SLOT_HOURS_JST) {
      const slot = new Date(Date.UTC(y, m, day, h - 9));
      if (slot.getTime() > now + minLeadHours * 3600e3 && !taken.has(slot.toISOString()) && out.length < count) out.push(slot.toISOString());
    }
  }
  return out;
}

// 予約済み（まだ公開されていない）猫ミームの本数。旧形式（ナレーション解説）の残りは数えない
// （2026-12-17 ユーザー指示: 旧形式の残り5本は 12/18〜12/22 の 12:00 に1日1本。猫ミームは 8:00・16:00 で別に回す）
export function futureCount(topics) {
  const now = Date.now();
  return topics.filter((t) => t.style === "neko" && t.publishedAt && new Date(t.publishedAt).getTime() > now).length;
}
