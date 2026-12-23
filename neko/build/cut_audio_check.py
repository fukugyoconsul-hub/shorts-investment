"""書き出した動画の、場面の変わり目の音を波形で見る（音は再生しない）。
使い方: python -X utf8 build/cut_audio_check.py stories/<id>.json → build/<id>/cuts.jpg
赤い線＝場面の変わり目。赤い線のすぐ右から音が立ち上がっていれば、ミームの音が頭から始まっている。2026-12-23"""
import json,sys,subprocess,pathlib
import numpy as np
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent)); from env import FF,FONT_LABEL
s=json.load(open(sys.argv[1],encoding='utf-8')); SR=16000; H=80; f=ImageFont.truetype(FONT_LABEL,14)
x=np.frombuffer(subprocess.run([FF,'-v','error','-i',f"renders/{s['id']}.mp4",'-vn','-ac','1','-ar',str(SR),'-f','s16le','-'],capture_output=True).stdout,np.int16).astype(float)/32768
t=0; W=460; im=Image.new('RGB',(W*3,((len(s['beats'])+2)//3)*130),'white'); d=ImageDraw.Draw(im)
for n,b in enumerate(s['beats']):
    X,Y=(n%3)*W,(n//3)*130; a=int((t-0.5)*SR)
    seg=np.concatenate([np.zeros(max(0,-a)),x[max(0,a):int((t+1.5)*SR)]]); N=512; hop=SR//220
    if len(seg)>N:
        S=20*np.log10(np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(seg,N)[::hop]*np.hanning(N),axis=1))[:,:150]+1e-4); S=np.clip((S-S.max()+60)/60,0,1)
        im.paste(Image.fromarray((255-255*S.T[::-1]).astype(np.uint8)).resize((min(440,S.shape[0]),75)),(X+5,Y+18))
        for k in range(0,len(seg)-160,160): v=20*np.log10(np.sqrt((seg[k:k+160]**2).mean())+1e-6); d.line([X+5+k/SR*220,Y+126,X+5+k/SR*220,Y+126-max(0,v+50)*.75],fill=(90,90,90))
    d.line([X+5+110,Y+18,X+5+110,Y+126],fill='red',width=2); d.text((X+5,Y),f"場面{n+1} {t:.1f}s {'/'.join(z['id'] for z in b['actors'])} {b.get('tag','')}",fill='black',font=f); t+=b['dur']
im.save(f"build/{s['id']}/cuts.jpg",quality=85); print(f"build/{s['id']}/cuts.jpg")
