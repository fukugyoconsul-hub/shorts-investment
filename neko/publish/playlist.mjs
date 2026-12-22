// メインチャンネルのショートを、すべて再生リスト「shorts動画」に入れる（2026-12-23 ユーザー指示
// 「ショート動画は全て以下の再生リストに格納するルールなので、投稿したショート動画は全て以下の再生リストでまとめるように」）
// 使い方: NEKO_CHANNEL=main node publish/playlist.mjs [--dry]
//   ・対象: 公開中のショート全部（手で投稿したものも含む）＋ 猫ミームの予約中の動画
//   ・古い動画から順に入れる（リストは追加した日が新しい順なので、最新が上に来る）。差し替えた旧版（published-main.json の replaced）はリストから外す
//   ・もう入っている動画は飛ばすので、何度動かしてもよい。毎日の自動実行（neko.yml の daily）でも動く
import { pathToFileURL } from "node:url";
import { youtubeClient, readJson, PUBLISHED, CHANNEL_ID, TARGET, jstLabel } from "./common.mjs";
export const SHORTS_PLAYLIST = "PLq-8x6QARPgayXw2n7RL_MwhMbO3ZWKRi";

async function listAll(youtube, playlistId) {
  const out = []; let pageToken;
  do {
    const r = await youtube.playlistItems.list({ part: ["contentDetails", "snippet"], playlistId, maxResults: 50, pageToken });
    out.push(...r.data.items); pageToken = r.data.nextPageToken;
  } while (pageToken);
  return out.map((i) => ({ itemId: i.id, videoId: i.contentDetails.videoId, title: i.snippet.title }));
}
// 公開日時（予約中は予約の日時）。消えた動画は出てこない
async function dates(youtube, ids) {
  const m = new Map();
  for (let k = 0; k < ids.length; k += 50) {
    const r = await youtube.videos.list({ part: ["snippet", "status"], id: ids.slice(k, k + 50), maxResults: 50 });
    for (const v of r.data.items) m.set(v.id, { date: v.status.publishAt ?? v.snippet.publishedAt, title: v.snippet.title });
  }
  return m;
}

export async function syncShortsPlaylist(youtube, { dry = false, log = console.log } = {}) {
  if (TARGET !== "main") throw new Error("再生リストはメインチャンネルだけ（NEKO_CHANNEL=main）");
  const pub = readJson(PUBLISHED, {});
  const recs = Object.values(pub);
  const live = recs.filter((r) => !r.replaced && !r.deletedAt && r.videoId).map((r) => r.videoId);
  const old = new Set(recs.filter((r) => r.replaced || r.deletedAt).map((r) => r.videoId));
  const shorts = (await listAll(youtube, "UUSH" + CHANNEL_ID.slice(2))).map((i) => i.videoId); // チャンネルの「ショート」タブと同じ一覧
  let list = await listAll(youtube, SHORTS_PLAYLIST);
  let removed = 0, added = 0;
  for (const it of list.filter((i) => old.has(i.videoId) && !live.includes(i.videoId))) {
    log(`外す（差し替えた旧版）: ${it.videoId} ${it.title}`);
    if (!dry) await youtube.playlistItems.delete({ id: it.itemId });
    removed++; list = list.filter((i) => i !== it);
  }
  const have = new Set(list.map((i) => i.videoId));
  const want = [...new Set([...shorts, ...live])].filter((v) => !have.has(v));
  const dt = await dates(youtube, want);
  const todo = want.filter((v) => dt.has(v)).sort((a, b) => dt.get(a).date.localeCompare(dt.get(b).date)); // 古いものから順に、上へ積む
  // このリストは「手動」以外の並び順（追加した日が新しい順）なので、位置は指定できない（manualSortRequired）。古い動画から入れれば最新が上に来る
  for (const v of todo) {
    log(`入れる: ${v} ${jstLabel(dt.get(v).date)} ${dt.get(v).title}`);
    if (!dry) await youtube.playlistItems.insert({ part: ["snippet"], requestBody: { snippet: { playlistId: SHORTS_PLAYLIST, resourceId: { kind: "youtube#video", videoId: v } } } });
    list.unshift({ videoId: v, title: dt.get(v).title }); added++;
  }
  log(`再生リスト「shorts動画」: 追加${added}本・外した旧版${removed}本・合計${list.length}本${dry ? "（確認だけ。書き込みなし）" : ""}`);
  return { added, removed, total: list.length };
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const { youtube } = await youtubeClient();
  await syncShortsPlaylist(youtube, { dry: process.argv.includes("--dry") });
}
