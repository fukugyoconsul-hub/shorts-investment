// ショートの縦型サムネイル（2026-12-23 発見）。公式: ショートのカスタムサムネイルは、動画の処理が終わってから（processingStatus が succeeded）送らないと反映されない
//   https://developers.google.com/youtube/v3/docs/thumbnails/set  反映されると snippet.thumbnails.shortsAspectRatio が付く
// 使い方: import { setShortsThumb } …／確認だけ: node publish/shorts_thumb.mjs --check <videoId…>／入れ直し: node publish/shorts_thumb.mjs <videoId>=<画像> …
import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import { spawnSync } from "node:child_process"; import { pathToFileURL } from "node:url";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export async function setShortsThumb(youtube, videoId, png, { waitMin = 12 } = {}) {
  const get = async () => (await youtube.videos.list({ part: ["snippet", "processingDetails"], id: [videoId] })).data.items?.[0];
  const end = Date.now() + waitMin * 60e3; let v;
  while ((v = await get())?.processingDetails?.processingStatus !== "succeeded") {
    if (!v) throw new Error("動画が見つかりません"); if (["failed", "terminated"].includes(v.processingDetails?.processingStatus)) throw new Error("動画の処理に失敗しています");
    if (Date.now() > end) throw new Error(`動画の処理が${waitMin}分たっても終わりません`); await sleep(15e3);
  }
  const jpg = path.join(os.tmpdir(), `thumb_${videoId}.jpg`);
  const r = spawnSync(process.env.PYTHON ?? "python", ["-c", "import sys; from PIL import Image; Image.open(sys.argv[1]).convert('RGB').save(sys.argv[2], quality=92)", png, jpg], { encoding: "utf-8" });
  if (r.status) throw new Error(r.stderr);
  const res = await youtube.thumbnails.set({ videoId, media: { mimeType: "image/jpeg", body: fs.createReadStream(jpg) } });
  let s = res.data.items?.[0]?.shortsAspectRatio;
  for (let i = 0; i < 6 && !s; i++) { await sleep(5e3); s = (await get()).snippet.thumbnails.shortsAspectRatio; }
  if (!s) throw new Error("送りましたが、縦型のサムネイルがまだ付いていません");
  return `縦型 ${s.width}x${s.height}`;
}
if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const { youtubeClient } = await import("./common.mjs"); const { youtube } = await youtubeClient(); const a = process.argv.slice(2);
  if (a[0] === "--check") {
    // YouTube の読み取りは、入れた直後しばらく「あり」「なし」が揺れる（2026-12-23）。無かったものは間をあけて5回まで読み直す
    let left = a.slice(1);
    for (let n = 0; n < 5 && left.length; n++) {
      if (n) await sleep(5e3); const miss = [];
      for (let i = 0; i < left.length; i += 50) for (const v of (await youtube.videos.list({ part: ["snippet", "status"], id: left.slice(i, i + 50) })).data.items) {
        const s = v.snippet.thumbnails.shortsAspectRatio; if (!s && n < 4) { miss.push(v.id); continue; }
        console.log(s ? `縦型あり ${s.width}x${s.height}` : "縦型なし", v.id, v.status.privacyStatus, v.status.publishAt ?? "", v.snippet.title.slice(0, 40)); if (!s) process.exitCode = 1; }
      left = miss;
    }
  } else for (const x of a) { const [id, png] = [x.slice(0, 11), x.slice(12)]; try { console.log("OK:", id, await setShortsThumb(youtube, id, png)); } catch (e) { console.error("失敗:", id, e.message); process.exitCode = 1; } }
}
