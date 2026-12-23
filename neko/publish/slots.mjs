// 予約の在庫を見て、今回いくつ作るかと、使う投稿枠を出す
// 使い方: node publish/slots.mjs [--target 6] [--max 3]
//   → 1行目に JSON {"queued":予約済み本数,"need":今回作る本数,"slots":[ISO...]}
import { describeSlot } from "./events.mjs";
import { usedTopics, freeSlots, futureCount, jstLabel, readJson, PUBLISHED, CLIPS, SLOT_HOURS_JST, TARGET as CHANNEL } from "./common.mjs";

const arg = (k, d) => {
  const i = process.argv.indexOf(k);
  return i > 0 ? Number(process.argv[i + 1]) : d;
};
const TARGET = arg("--target", 6); // 最低でも持っておく本数。上限はない（2026-12-23 ユーザー「最低6本以上キープ。6～7本の数字にこだわらず、何本でもストックしておいてOK」）
const MAX = arg("--max", 3); // 1回で作る上限

const topics = usedTopics();
const queued = futureCount(topics);
// 在庫が6本以上あっても、先の日付に飛び飛びで入っていると途中の日が空く。直近の TARGET 本ぶんの枠（メインは6日間）に空きがあれば、その分も作る
const horizon = Date.now() + (TARGET / SLOT_HOURS_JST.length) * 86400e3;
const gaps = freeSlots(topics, 99).filter((s) => new Date(s).getTime() <= horizon).length;
const need = Math.max(0, Math.min(Math.max(TARGET - queued, gaps), MAX));
const slots = freeSlots(topics, need);
console.log(JSON.stringify({ queued, need: slots.length, slots }));
console.log(`予約済み ${queued}本 / 目標 ${TARGET}本 → 今回 ${slots.length}本: ${slots.map(jstLabel).join("、") || "なし"}`);
for (const s of slots) console.log("  枠 " + describeSlot(s)); // その日の行事・ネットの日・触れない日（2026-12-23）
const clipDays = CHANNEL === "main" ? Object.values(readJson(CLIPS, {})).filter((r) => !r.deletedAt && new Date(r.publishAt) > Date.now()).map((r) => jstLabel(r.publishAt)).sort() : [];
if (clipDays.length) console.log(`横動画の切り抜きの日（1日1本なので動物ミームは入れない）: ${clipDays.join("、")}`); // 2026-12-24
const pub = readJson(PUBLISHED, {});
const unfinished = Object.entries(pub).filter(([, p]) => !(p.thumb && p.repo && p.sheet));
if (unfinished.length) console.log(`途中で止まった投稿あり（node publish/publish.mjs stories/<id>.json で続きをやる）: ${unfinished.map(([k]) => k).join(", ")}`);
