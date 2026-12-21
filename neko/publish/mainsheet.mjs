// メインチャンネルの投稿動画一覧シート（タブ「投稿動画（一覧）」）に猫ミームの行を書く・直す
// 2026-12-20 ユーザー指示「ストックしたり更新する度に、以下のシートを更新してください」（C列「ステータス」はユーザーが追加）
// 列: A動画形式 B投稿日 Cステータス Dタイトル E動画URL Fサムネイル G概要欄 Hタグ。I〜L（SEOの作業の列）は書かない（Kのチェックボックスは新しい行だけ FALSE）
// 変更してよいのはこのタブだけ（2026-12-20 ユーザー「一旦、あなたが変更を加えてもいいのはこのタブのみで」）。シートはサービスアカウントに共有済み
// 守ること: 1行目は変えない／A列・C列はプルダウンの値だけ／投稿日の新しい順（上が新しい）／他のタブは触らない
import { mainSheetsClient, MAIN_SHEET_ID, MAIN_SHEET_GID, jstLabel } from "./common.mjs";

// replaceVideoId: 作り直して差し替えた動画のとき、旧版の行をそのまま新しい版に書き換える（行を増やさない。2026-12-22）
export async function upsertMainSheet({ videoId, date, status, title, description, tags, replaceVideoId }) {
  if (!["公開", "公開予約", "限定公開", "非公開", "その他"].includes(status)) throw new Error(`ステータスの値が違います: ${status}`);
  const sheets = mainSheetsClient();
  const meta = await sheets.spreadsheets.get({ spreadsheetId: MAIN_SHEET_ID, fields: "sheets.properties(sheetId,title)" });
  const tab = meta.data.sheets.find((s) => s.properties.sheetId === MAIN_SHEET_GID)?.properties.title;
  if (!tab) throw new Error("投稿動画（一覧）のタブが見つかりません");
  const q = `'${tab}'`;
  const day = jstLabel(date).split(" ")[0];
  const rows = (await sheets.spreadsheets.values.get({ spreadsheetId: MAIN_SHEET_ID, range: `${q}!A2:E` })).data.values ?? [];
  const vals = ["ショート", day, status, title, `https://www.youtube.com/shorts/${videoId}`, `https://i.ytimg.com/vi/${videoId}/hqdefault.jpg`,
                description, (tags ?? []).join(",")];
  let i = rows.findIndex((r) => (r[4] ?? "").includes(videoId));
  if (i < 0 && replaceVideoId) i = rows.findIndex((r) => (r[4] ?? "").includes(replaceVideoId));
  if (i >= 0) {
    await sheets.spreadsheets.values.update({ spreadsheetId: MAIN_SHEET_ID, range: `${q}!A${i + 2}:H${i + 2}`, valueInputOption: "USER_ENTERED", requestBody: { values: [vals] } });
    return `${i + 2}行目を更新`;
  }
  const t = (s) => { const m = String(s ?? "").match(/(\d{4})\/(\d{1,2})\/(\d{1,2})/); return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : 0; };
  let at = rows.findIndex((r) => t(r[1]) <= t(day));
  if (at < 0) at = rows.length;
  const row = at + 2;
  await sheets.spreadsheets.batchUpdate({ spreadsheetId: MAIN_SHEET_ID, requestBody: { requests: [{ insertDimension: {
    range: { sheetId: MAIN_SHEET_GID, dimension: "ROWS", startIndex: row - 1, endIndex: row }, inheritFromBefore: row > 2 } }] } });
  await sheets.spreadsheets.values.update({ spreadsheetId: MAIN_SHEET_ID, range: `${q}!A${row}:H${row}`, valueInputOption: "USER_ENTERED", requestBody: { values: [vals] } });
  await sheets.spreadsheets.values.update({ spreadsheetId: MAIN_SHEET_ID, range: `${q}!K${row}`, valueInputOption: "USER_ENTERED", requestBody: { values: [[false]] } });
  return `${row}行目に追加`;
}
