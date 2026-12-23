// 横動画の切り抜きを今回作るか、作るならどの日に入れるかを出す（2026-12-24 ユーザー「切り抜きも自動化」「頻度は動物系ミーム3～5に対して、切り抜き系は1」）
//   使い方: NEKO_CHANNEL=main node publish/clip_slots.mjs [--ahead 28]   → 1行目に JSON {"need":0か1,"slot":ISO,"waiting":[関連動画のボタン待ち]}
//   ・前の切り抜きから5日後が基本（4〜6日後。動物ミーム3〜5本に切り抜き1本）。祝日・行事・触れない日・埋まっている日は避ける
//   ・公開まで10日以上あける（ユーザーが見る時間と、「関連動画」のボタンを Studio で付ける時間）。28日先まで埋まっていれば作らない
import { fileURLToPath } from "node:url";
import { CLIPS, readJson, jstLabel, dayTaken } from "./common.mjs";
import { clipProblem, avoidFor, eventFor } from "./events.mjs";
const DAY = 86400e3, HOUR = 19;
export const liveClips = () => Object.entries(readJson(CLIPS, {})).filter(([, r]) => !r.deletedAt && r.publishAt).map(([id, r]) => ({ id, ...r, at: new Date(r.publishAt).getTime() })).sort((a, b) => a.at - b.at);
const at19 = (ms) => { const j = new Date(ms + 9 * 3600e3); return Date.UTC(j.getUTCFullYear(), j.getUTCMonth(), j.getUTCDate(), HOUR - 9); };
export const badDay = (iso, id = null) => clipProblem(iso) ?? (avoidFor(iso) ? "触れない日" : null) ?? (eventFor(iso) ? "行事・ネタの日" : null) ?? dayTaken(iso, id);
// 次の切り抜きの日。leadDays＝今から最低何日あけるか
export function nextClipSlot({ leadDays = 10, exceptId = null } = {}) {
  const last = liveClips().filter((c) => c.id !== exceptId).at(-1)?.at ?? 0, first = Date.now() + leadDays * DAY;
  const ok = (ms) => ms >= first && !badDay(new Date(ms).toISOString(), exceptId);
  if (last) for (const d of [5, 4, 6]) if (ok(at19(last + d * DAY))) return new Date(at19(last + d * DAY)).toISOString();
  for (let k = 0; k < 90; k++) { const ms = at19(Math.max(first, last ? last + 7 * DAY : first) + k * DAY); if (ok(ms)) return new Date(ms).toISOString(); }
  return null;
}
if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const i = process.argv.indexOf("--ahead"), ahead = i > 0 ? Number(process.argv[i + 1]) : 28;
  const future = liveClips().filter((c) => c.at > Date.now()), slot = nextClipSlot(), need = slot && new Date(slot).getTime() - Date.now() <= ahead * DAY ? 1 : 0;
  console.log(JSON.stringify({ need, slot, waiting: future.filter((c) => !c.related).map((c) => c.id) }));
  console.log(`切り抜きの予約 ${future.length}本: ${future.map((c) => `${jstLabel(c.publishAt)} ${c.title}${c.related ? "" : "【関連動画のボタン待ち】"}`).join("／") || "なし"}`);
  console.log(need ? `今回1本作る → ${jstLabel(slot)}` : `今回は作らない（次の枠 ${slot ? jstLabel(slot) : "なし"} は${ahead}日より先）`);
}
