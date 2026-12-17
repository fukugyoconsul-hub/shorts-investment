# 12/17までの台本（classic）を新しい型（simple）で作り直すときの書き方の道具（samples/redo/ を作るのに使った）
import json
def B(tag, bg, dur, mid, say, ss=0, h=1050, pop=None, burst=None, label=None, label_color=None, stamp=None, **kw):
    a = {"id": mid, "ss": ss, "h": h, **kw}
    if label: a["label"] = label
    if label_color: a["label_color"] = label_color
    ph = {"t": 0, "say": say}
    if pop: ph["pop"] = pop if isinstance(pop, dict) else {"text": pop, "color": "green" if pop.startswith("+") else "red"}
    b = {"tag": tag, "bg": bg, "dur": dur, "actors": [a], "phases": [ph]}
    if burst: b["burst"] = burst
    if stamp: b["stamp"] = stamp
    return b
def save(src, beats, path, note="2026-12-18 新しい型（simple）で作り直した案。予約済みの旧版との差し替えはユーザーの了承待ち", **over):
    old = json.load(open(src, encoding="utf-8"))
    keep = {k: old[k] for k in ("format", "genre", "ending", "title", "bgm", "thumb", "upload") if k in old}
    s = {"id": old["id"], "layout": "simple", **keep, "unit": old.get("unit", "円"), **over, "beats": beats, "qa": {"ok": False, "note": note}}
    s = {k: s[k] for k in ["id", "layout", "format", "genre", "ending", "title", "unit", "bgm", "beats", "thumb", "upload", "qa"] if k in s}
    json.dump(s, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(path, round(sum(b["dur"] for b in beats), 1), "秒", len(beats), "場面")
