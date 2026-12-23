// 「関連動画」（左下の本編ボタン）が付いていない切り抜きを、そのまま公開させない番人。毎日の実行の最初に動く
//   ボタンは YouTube の API では付けられず、Studio の画面で付ける（付けたら published-clips.json の related を true にする）。
//   公開まで48時間を切ってもボタンが無い切り抜きは、いちばん後ろの切り抜きの枠に回す（消さない・上げ直さない）
//   使い方: NEKO_CHANNEL=main node publish/clip_guard.mjs [--dry]
import { spawnSync } from "node:child_process";
import path from "node:path";
import { ROOT, jstLabel } from "./common.mjs";
import { liveClips, nextClipSlot } from "./clip_slots.mjs";
const H = 3600e3, wait = liveClips().filter((c) => c.at > Date.now() + .6 * H && !c.related);
for (const c of wait) {
  const left = (c.at - Date.now()) / H;
  if (left > 48) { if (left < 24 * 7) console.log(`::warning::切り抜き「${c.title}」（${jstLabel(c.publishAt)} 公開）に、本編へのボタン（関連動画）がまだ付いていません`); continue; }
  const to = nextClipSlot({ leadDays: 7, exceptId: c.id });
  console.log(`::warning::切り抜き「${c.title}」は本編へのボタンが無いまま公開時刻が近いので、${jstLabel(to)} に回します`);
  if (!process.argv.includes("--dry")) spawnSync("node", [path.join(ROOT, "publish", "reschedule.mjs"), c.id, to], { stdio: "inherit", cwd: ROOT });
}
console.log(`本編ボタン待ちの切り抜き: ${wait.length}本`);
