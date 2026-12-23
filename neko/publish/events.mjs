// 日付つきのネタ（research/seasonal.json）を投稿のしくみから見るための部分
// 2026-12-23 ユーザー指示: 有名な行事・ネットで話題の日はそれにちなんだ動画にする／災害などのセンシティブな日は触れない
import path from "node:path";
import { ROOT, readJson, writeJson } from "./common.mjs";

export const SEASONAL = path.join(ROOT, "research", "seasonal.json");
const W = "日月火水木金土";
export const jstDate = (iso) => new Date(new Date(iso).getTime() + 9 * 3600e3).toISOString().slice(0, 10); // 2026-12-31
export const eventFor = (iso) => readJson(SEASONAL, { items: [] }).items.find((x) => x.date === jstDate(iso)) ?? null;
export function avoidFor(iso) {
  const s = readJson(SEASONAL, {});
  const a = (s.avoid ?? []).find((x) => x.md === jstDate(iso).slice(5));
  return a ? { ...a, how: s.avoid_how } : null;
}

// 枠の説明（slots.mjs が出す）
export function describeSlot(iso) {
  const d = jstDate(iso), e = eventFor(iso), a = avoidFor(iso), h = readJson(SEASONAL, {}).holidays?.[d], out = [];
  if (e) out.push(`【${e.level}】${e.event ?? "通常の話"}${e.used ? `（作成済み ${e.used}）` : ""}: ${e.idea}${e.bg ? `／背景: ${e.bg}` : ""}${e.note ? `／注意: ${e.note}` : ""}`);
  else if (h) out.push(`【祝日】${h}（動物ミームの日。祝日・連休らしさを少し入れる）`);
  if (a) out.push(`【触れない日】${a.what}。${a.how}（台本に "calm": true）`);
  return `${d}（${W[new Date(d + "T00:00:00Z").getUTCDay()]}）${out.join(" ") || "行事なし"}`;
}

// この台本をこの枠に入れてよいか。だめなら理由の文を返す
export function eventProblem(story, iso) {
  const e = eventFor(iso), a = avoidFor(iso), d = jstDate(iso);
  if (a && story.calm !== true) return `${d} は「${a.what}」の日です。${a.how}。守れていたら台本に "calm": true を書く`;
  if (a && story.event === d) return `${d} は「${a.what}」の日なので、イベントの話にしない`;
  if (e?.event && e.level === "必ず" && story.event !== d && e.used !== story.id)
    return `${d} は「${e.event}」の枠です（research/seasonal.json）。ちなんだ話を作って台本に "event": "${d}" を書くか、この動画は別の日の枠に入れる`;
  if (story.event && story.event !== d) return `台本の event は ${story.event} なのに、枠は ${d} です`;
  return null;
}

// 横動画の切り抜きをこの日に入れてよいか。祝日・行事の日は動物ミームだけ（2026-12-24 ユーザー「祭日やイベントのときは動物系ミーム、それ以外の普通の日は動物系ミームor横動画の切り抜き」）
export function clipProblem(iso) {
  const d = jstDate(iso), e = eventFor(iso), h = readJson(SEASONAL, {}).holidays?.[d];
  const name = e?.event ?? h;
  return name ? `${d} は「${name}」の日です。祝日・行事の日は動物ミームにするので、切り抜きは普通の日に入れる` : null;
}

// 投稿できたら used に台本のidを書く
export function markEventUsed(story, iso) {
  const s = readJson(SEASONAL, null), x = s?.items.find((i) => i.date === jstDate(iso));
  if (!x || x.used || (x.event && story.event !== x.date)) return false;
  x.used = story.id; writeSeasonal(s); return true;
}
export function writeSeasonal(s) { writeJson(SEASONAL, s); }
