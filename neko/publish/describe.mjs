// 猫ミームショートの概要欄を作る（publish.mjs と redescribe.mjs が使う）
// ひとこと解説（upload.note）と「当チャンネルで制作」の一文は、再利用・量産型コンテンツと見なされないための対策（2026-12-23 ユーザー指示）。
// YouTube の審査は概要欄も見るため、独自の話と解説が付いていることを文字でも示す
export const hashtagsOf = (up) => ["#猫ミーム", "#shorts", ...(up.hashtags ?? [])].filter((v, i, a) => a.indexOf(v) === i).slice(0, 8);
export function describe(story) {
  const up = story.upload ?? {};
  const bgmUsed = story.bgm?.credit && (story.bgm.beats === "auto" || (story.bgm.beats ?? []).length);
  return [
    up.hook,
    ...(up.note ? ["", "【ひとこと解説】", up.note] : []),
    "", "ストーリー・セリフ・編集は当チャンネルで制作しています。",
    ...(bgmUsed ? ["", story.bgm.credit.replace(" Licensed", "\nLicensed").replace(" http", "\nhttp")] : []),
    "", hashtagsOf(up).join(" "),
  ].join("\n");
}
