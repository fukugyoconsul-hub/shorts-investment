"""ミームの中身を時間つきで見る: 1本1行に10コマ（動物の部分を切り出して大きく）＋0.5秒ごとの音量。
使い方: python -X utf8 build/meme_timeline.py build/_memes/tl.jpg m040 m305 ...
→ 画像を Read して、見せ場の秒（ss）・途中で別の映像に変わる秒（until）・暗さ・切り口を確かめる。
2026-12-22 追加（meme_sheet.py のコマは小さくて表情が分からなかったため）"""
import json,sys,subprocess,pathlib,re
import numpy as np
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,'build'); from env import FF,FONT_LABEL
C={x['id']:x for x in json.load(open('assets/memes/catalog.json',encoding='utf-8'))}
out=sys.argv[1]; ids=sys.argv[2:]; f=ImageFont.truetype(FONT_LABEL,18); N=10
rows=[]
for i in ids:
    c=C[i]; src='assets/memes/'+c['file']; sec=c['sec']
    r=subprocess.run([FF,'-hide_banner','-nostats','-i',src,'-af','asetnsamples=24000,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level','-f','null','-'],capture_output=True,text=True,encoding='utf-8',errors='ignore')
    db=[max(-99,float(x)) for x in re.findall(r'RMS_level=(-?[\d.]+|-inf)',r.stderr.replace('-inf','-99'))]
    ims=[]
    for k in range(N):
        t=sec*(k+0.5)/N; o=pathlib.Path('build/_memes')/f'_tl_{i}_{k}.png'
        subprocess.run([FF,'-v','error','-y','-ss',f'{t:.2f}','-i',src,'-frames:v','1','-vf','scale=-2:360',str(o)])
        ims.append((t,Image.open(o).convert('RGB')))
    arrs=[np.asarray(im).astype(int) for _,im in ims]
    g=np.zeros(arrs[0].shape[:2],bool)
    for a in arrs: g|=~((a[...,1]>110)&(a[...,1]>a[...,0]+35)&(a[...,1]>a[...,2]+35))
    ys,xs=np.where(g); box=(max(0,xs.min()-2),max(0,ys.min()-2),xs.max()+2,ys.max()+2) if len(xs) else None
    row=Image.new('RGB',(N*190+150,230),'white'); d=ImageDraw.Draw(row)
    d.text((4,4),i,fill='red',font=f); d.text((4,28),c['name'][:16],fill='black',font=f); d.text((4,52),f"{sec}s",fill='black',font=f)
    for k,(t,im) in enumerate(ims):
        im=im.crop(box) if box else im; im.thumbnail((184,190)); row.paste(im,(150+k*190,2))
        j=int(t*2); v=db[j] if j<len(db) else -99
        d.text((150+k*190,200),f"{t:.1f}s {v:.0f}dB",fill='red' if v>-40 else 'gray',font=f)
    rows.append(row)
sh=Image.new('RGB',(rows[0].width,len(rows)*232),'white')
for k,r in enumerate(rows): sh.paste(r,(0,k*232))
sh.save(out,quality=80); print(out)
