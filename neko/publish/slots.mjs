// 予約の在庫を見て、今回いくつ作るかと、使う投稿枠を出す
// 使い方: node publish/slots.mjs [--target 6] [--max 3]
//   → 1行目に JSON {"queued":予約済み本数,"need":今回作る本数,"slots":[ISO...]}
import { usedTopics, freeSlots, futureCount, jstLabel, readJson, PUBLISHED } from "./common.mjs";

const arg = (k, d) => {
  const i = process.argv.indexOf(k);
  return i > 0 ? Number(process.argv[i + 1]) : d;
};
const TARGET = arg("--target", 6); // 常に3日分（1日2本）を予約しておく
const MAX = arg("--max", 3); // 1回で作る上限

const topics = usedTopics();
const queued = futureCount(topics);
const need = Math.max(0, Math.min(TARGET - queued, MAX));
const slots = freeSlots(topics, need);
console.log(JSON.stringify({ queued, need: slots.length, slots }));
console.log(`予約済み ${queued}本 / 目標 ${TARGET}本 → 今回 ${slots.length}本: ${slots.map(jstLabel).join("、") || "なし"}`);
const pub = readJson(PUBLISHED, {});
const unfinished = Object.entries(pub).filter(([, p]) => !(p.thumb && p.repo && p.sheet));
if (unfinished.length) console.log(`途中で止まった投稿あり（node publish/publish.mjs stories/<id>.json で続きをやる）: ${unfinished.map(([k]) => k).join(", ")}`);
