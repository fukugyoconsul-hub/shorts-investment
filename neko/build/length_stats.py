# 流行リサーチの結果（research/<日付>/data.json）から、伸びている動画の「長さ」を集計する（週次リサーチの手順2b）
# 使い方: python -X utf8 build/length_stats.py [research/<日付>/data.json]   → 標準出力に Markdown の表
# 2026-12-18 追加: ユーザー指摘「それぞれ尺が短い」。直近1年の上位285本は中央値62秒だった（STORY_GUIDE.md「長さと場面」）
import json, pathlib, statistics as st, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else sorted((ROOT / "research").glob("20*/data.json"))[-1]
rows = [r for r in json.load(open(src, encoding="utf-8"))["top"] if r.get("sec")]
bands = [(0, 20, "20秒未満"), (20, 40, "20〜40秒"), (40, 55, "40〜55秒"), (55, 66, "55〜65秒"), (66, 91, "66〜90秒"), (91, 999, "91秒以上")]
JP = ("猫ミーム", "あるある", "会社", "社会人", "年収", "お金", "給料", "税", "副業", "投資", "貯金", "ボーナス")

def table(rs, name):
    out = [f"### {name}（{len(rs)}本。{src.parent.name} の流行リサーチの上位）", "",
           f"長さの中央値: {st.median([r['sec'] for r in rs]) if rs else '-'}秒", "",
           "| 長さ | 本数 | 1日あたり再生の中央値 |", "|---|---|---|"]
    for a, b, label in bands:
        g = [r for r in rs if a <= r["sec"] < b]
        if g: out.append(f"| {label} | {len(g)} | {int(st.median([r['perDay'] for r in g])):,} |")
    return out + [""]

md = table(rows, "全部") + table([r for r in rows if any(k in r["title"] for k in JP)], "日本語のお金・仕事・あるある系")
print("\n".join(md))
