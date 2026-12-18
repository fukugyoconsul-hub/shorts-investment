"""縁取り文字の描き方（make_short.py・make_thumb.py 共通）

太いふちの文字は、ふちが字の内側にも広がるので、「8」「年」「円」の中のような閉じた穴が
小さければふちで埋まり、大きければ真ん中に背景が透けて残る。字によって穴が黒かったり
背景だったりしてそろわない（2026-12-19 ユーザー指摘「『年』の四角の中だけ黒塗りされていない。28の『8』もそう」）。
閉じた穴（字と字の間でふちに囲まれた所も含む）は、いちばん外側のふちの色で埋めてから字を描く。
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def solid_text(img, xy, s, font, fill, layers):
    """img（RGB か RGBA）の xy（ImageDraw.text と同じ位置）に s を描く。
    layers は [(ふちの太さ, 色), ...] を外側から順に。閉じた穴は layers[0] の色で埋める"""
    sw0, col0 = layers[0]
    l, t, r, b = font.getbbox(s, stroke_width=sw0)
    x, y = xy; pad = 4
    x0, y0 = int(x + l) - pad, int(y + t) - pad
    w, h = int(r - l) + 2 * pad + 2, int(b - t) + 2 * pad + 2
    m = Image.new("L", (w + 2, h + 2), 0)  # まわりに1pxの余白（外側の塗りつぶしの始まり）
    ImageDraw.Draw(m).text((x - x0 + 1, y - y0 + 1), s, font=font, fill=255, stroke_width=sw0, stroke_fill=255)
    m = m.point(lambda v: 255 if v > 127 else 0)
    ImageDraw.floodfill(m, (0, 0), 128)  # 外側とつながる所＝128。残った0が閉じた穴
    hole = np.asarray(m) == 0
    if hole.any():
        # 2px 広げる（ふちとの境目の半透明の画素に背景が透けて細い線が出るのを防ぐ。広げた分はこの後のふちの下に隠れる）
        hm = Image.fromarray(hole.astype(np.uint8) * 255, "L").filter(ImageFilter.MaxFilter(5))
        img.paste(Image.new(img.mode, hm.size, col0), (x0 - 1, y0 - 1), hm)
    d = ImageDraw.Draw(img)
    for sw, sc in layers:
        d.text(xy, s, font=font, fill=fill, stroke_width=sw, stroke_fill=sc)


def solid_center(img, cx, cy, s, font, fill, layers):
    """字の見た目の箱（getbbox）の中心を (cx, cy) にそろえて solid_text で描く"""
    bb = font.getbbox(s)
    solid_text(img, (cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), s, font, fill, layers)
