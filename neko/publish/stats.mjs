// 投稿した猫ミームショートの数字を集めて research/performance.md に書く（次の台本の型・ジャンル・ミーム選びに使う）
// 使い方: node publish/stats.mjs
import fs from "node:fs";
import path from "node:path";
import { google } from "googleapis";
import { ROOT, PUBLISHED, CLIPS, readJson, writeJson, youtubeClient, jstLabel } from "./common.mjs";

const pub = readJson(PUBLISHED, {});
const live = Object.entries(pub).filter(([, p]) => p.videoId && !p.replaced && new Date(p.publishAt).getTime() < Date.now());  // replaced＝差し替えた旧版（非公開）
// 台本の長さ（秒）と採点（qa.note の「採点9/10」）。長さ・採点と伸び方の関係を週次リサーチで見る（2026-12-18 追加）
const storyInfo = (sid) => { try { const s = readJson(path.join(ROOT, "stories", `${sid}.json`)); const m = /採点\s*(\d+)\s*\/\s*10/.exec(s.qa?.note ?? "");
  return { sec: Math.round(s.beats.reduce((t, b) => t + b.dur, 0)), score: m ? Number(m[1]) : null, ending: s.ending ?? null }; } catch { return { sec: null, score: null, ending: null }; } };
const band = (sec) => sec == null ? "不明" : sec < 40 ? "40秒未満" : sec < 55 ? "40〜55秒" : sec <= 65 ? "55〜65秒" : "65秒超";
const { youtube, auth } = await youtubeClient();
const stats = new Map();
for (let i = 0; i < live.length; i += 50) {
  const r = await youtube.videos.list({ part: ["statistics"], id: live.slice(i, i + 50).map(([, p]) => p.videoId) });
  for (const v of r.data.items ?? []) stats.set(v.id, v.statistics);
}
// 平均視聴率（取れなければ空欄）
const avp = new Map();
try {
  const ya = google.youtubeAnalytics({ version: "v2", auth });
  const ids = live.map(([, p]) => p.videoId);
  for (let i = 0; i < ids.length; i += 200) {
    const r = await ya.reports.query({ ids: "channel==MINE", startDate: "2026-12-01", endDate: new Date().toISOString().slice(0, 10),
      metrics: "views,averageViewPercentage,subscribersGained", dimensions: "video", filters: `video==${ids.slice(i, i + 200).join(",")}` });
    for (const row of r.data.rows ?? []) avp.set(row[0], { pct: row[2], subs: row[3] });
  }
} catch (e) { console.log("平均視聴率は取れませんでした:", e.message.slice(0, 120)); }

// チャンネル全体の日別の流入（2026-12-13 からショートのフィードの流入が急に止まったため、毎日見張る。2026-12-17 追加）
let reach = [];
try {
  const ya = google.youtubeAnalytics({ version: "v2", auth });
  const start = new Date(Date.now() - 16 * 864e5).toISOString().slice(0, 10);
  const r = await ya.reports.query({ ids: "channel==MINE", startDate: start, endDate: new Date().toISOString().slice(0, 10),
    metrics: "views", dimensions: "day,insightTrafficSourceType", sort: "day" });
  const by = new Map();
  for (const [day, src, v] of r.data.rows ?? []) { const d = by.get(day) ?? { all: 0, SHORTS: 0, YT_SEARCH: 0 }; d.all += v; if (src in d) d[src] += v; by.set(day, d); }
  reach = [...by].map(([day, d]) => ({ day, ...d }));
} catch (e) { console.log("チャンネル全体の流入は取れませんでした:", e.message.slice(0, 120)); }
const lastReach = reach.at(-1);
if (lastReach) console.log(`フィード流入（分析データの最新日 ${lastReach.day}）: ショートのフィード ${lastReach.SHORTS} 回 / 検索 ${lastReach.YT_SEARCH} 回 / 全体 ${lastReach.all} 回`);

const rows = live.map(([sid, p]) => {
  const s = stats.get(p.videoId) ?? {}; const a = avp.get(p.videoId) ?? {};
  const days = Math.max((Date.now() - new Date(p.publishAt).getTime()) / 864e5, 0.5);
  return { sid, ...p, views: Number(s.viewCount ?? 0), likes: Number(s.likeCount ?? 0), comments: Number(s.commentCount ?? 0),
           perDay: Number(s.viewCount ?? 0) / days, pct: a.pct, subs: a.subs, days, ...storyInfo(sid), get band() { return band(this.sec); } };
}).sort((a, b) => b.perDay - a.perDay);

// 再生が極端に少ない動画（公開から1日以上・50回未満）を見張る。2026-12-19〜20 に公開した2本は、YouTube側のショート配信の不具合（公式が12/21に認めて修正）で5回と27回だった（2026-12-23 追加）
const stuck = rows.filter((r) => r.days >= 1 && r.views < 50);
if (stuck.length) console.log("要確認: 公開から1日以上たっても50回未満 → " + stuck.map((r) => `${r.sid}（${r.views}回）`).join("・") + "。中身のせいと決める前に、その日のチャンネル全体のフィード流入と YouTube の公式の不具合情報を見る。勝手に消さない・上げ直さない（ユーザーに知らせる）");

// 横動画の切り抜き（2026-12-24〜）。目的は本編への誘導なので、本編の再生が公開後にどれだけ増えたかも並べる
const clips = readJson(CLIPS, {}), pubClips = Object.entries(clips).filter(([, r]) => r.videoId && !r.deletedAt && new Date(r.publishAt).getTime() < Date.now());
const clipRows = [];
if (pubClips.length) {
  const ids = [...new Set(pubClips.flatMap(([, r]) => [r.videoId, r.longId]))], v = new Map();
  for (let i = 0; i < ids.length; i += 50) for (const x of (await youtube.videos.list({ part: ["statistics"], id: ids.slice(i, i + 50) })).data.items ?? []) v.set(x.id, x.statistics);
  let ch = false;
  for (const [id, r] of pubClips) {
    const now = Number(v.get(r.longId)?.viewCount ?? 0), views = Number(v.get(r.videoId)?.viewCount ?? 0), days = Math.max((Date.now() - new Date(r.publishAt).getTime()) / 864e5, 0.5);
    if (r.longBase == null && now) { r.longBase = now; ch = true; }
    clipRows.push(`| ${id} | ${jstLabel(r.publishAt)} | ${r.title} | ${views} | ${Math.round(views / days)} | ${v.get(r.videoId)?.likeCount ?? ""} | +${now - (r.longBase ?? now)}（計${now}） |`);
  }
  if (ch) writeJson(CLIPS, clips);
}

const group = (key) => {
  const m = new Map();
  for (const r of rows) for (const k of [].concat(r[key] ?? "不明")) { const g = m.get(k) ?? []; g.push(r); m.set(k, g); }
  return [...m].map(([k, g]) => `| ${k} | ${g.length} | ${Math.round(g.reduce((s, r) => s + r.perDay, 0) / g.length)} |`).join("\n");
};
const md = [
  `# 猫ミームショートの数字（${new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 16).replace("T", " ")} JST 更新）`,
  "",
  "公開済みの本数: " + rows.length + "（公開から2日未満の動画はまだ判断しない）",
  "",
  "## チャンネル全体の流入（日別。分析データは1〜2日遅れて届く）",
  "2026-12-13 からショートのフィードの流入が急に止まった（12/12 1,799回 → 12/14 3回、検索からは続いていた。Studioに警告なし）。フィードの数字が戻るかを毎日見る。",
  "",
  "| 日 | 全体 | ショートのフィード | 検索 |", "|---|---|---|---|",
  ...reach.map((d) => `| ${d.day} | ${d.all} | ${d.SHORTS} | ${d.YT_SEARCH} |`),
  "",
  ...(stuck.length ? ["## 要確認（公開から1日以上・50回未満）", ...stuck.map((r) => `- ${r.sid}: ${r.views}回（${jstLabel(r.publishAt)} 公開）`), "- 2026-12-18夜〜20 はYouTube側でショートの配信が止まる不具合があった（公式 https://support.google.com/youtube/thread/482115875?hl=ja ）。この期間の数字は、型・ジャンル・ミームの良し悪しの判断に使わない", ""] : []),
  "## 動画ごと（1日あたり再生の多い順）",
  "| 台本 | 公開 | 型 | ジャンル | 長さ | 採点 | 再生 | 1日あたり | 平均視聴率 | 高評価 | 登録 |",
  "|---|---|---|---|---|---|---|---|---|---|---|",
  ...rows.map((r) => `| ${r.sid} | ${jstLabel(r.publishAt)} | ${r.format ?? ""} | ${r.genre ?? ""} | ${r.sec ?? ""}秒 | ${r.score ?? ""} | ${r.views} | ${Math.round(r.perDay)} | ${r.pct != null ? r.pct.toFixed(1) + "%" : ""} | ${r.likes} | ${r.subs ?? ""} |`),
  "",
  ...(clipRows.length ? ["## 横動画の切り抜き（目的は本編への誘導）", "| id | 公開 | 題名 | 再生 | 1日あたり | 高評価 | 本編の再生の増え方（公開後） |", "|---|---|---|---|---|---|---|", ...clipRows, ""] : []),
  "## 型ごと（平均の1日あたり再生）",
  "| 型 | 本数 | 1日あたり |", "|---|---|---|", group("format"),
  "",
  "## ジャンルごと",
  "| ジャンル | 本数 | 1日あたり |", "|---|---|---|", group("genre"),
  "",
  "## オチの型ごと（共感／どんでん返し／ループ。2026-12-23 から記録。それより前の「オチ」は区別なし）",
  "| オチの型 | 本数 | 1日あたり |", "|---|---|---|", group("ending"),
  "",
  "## 長さごと（2026-12-18 から約60秒に変更。それまでは20〜31秒）",
  "| 長さ | 本数 | 1日あたり |", "|---|---|---|", group("band"),
  "",
].join("\n");
fs.writeFileSync(path.join(ROOT, "research", "performance.md"), md);
console.log(md.split("\n").slice(0, 14).join("\n"));
