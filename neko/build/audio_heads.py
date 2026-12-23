"""場面の音の始まりを波形とスペクトログラムで見る（音は再生しない）。
使い方: python -X utf8 build/audio_heads.py build/_memes/heads.jpg stories/021_jumbo_atari.json ...   → 全場面（mute・差し替え曲を除く）
        python -X utf8 build/audio_heads.py build/_memes/heads.jpg m463@1.2+4.4 ...                  → 素材@ss+長さ
  --mid を付けると「途中から始まる」場面だけを絵にする。
赤い線＝場面の始まり（ss）、青い線＝終わり。赤い線のすぐ左にも大きな音があれば「音が途中から始まる」。
2026-12-23 追加（ユーザー指摘「音源が途中から始まっている感じで少し変」021 の m463 ss 1.2）"""
import json,sys,subprocess,re
import numpy as np
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from env import FF,FONT_LABEL
SR=16000; f=ImageFont.truetype(FONT_LABEL,16); PX=110; HOP=160
def pcm(path):
    r=subprocess.run([FF,'-v','error','-i',str(path),'-vn','-ac','1','-ar',str(SR),'-f','s16le','-'],capture_output=True)
    return np.frombuffer(r.stdout,np.int16).astype(float)/32768
def rms(x):
    n=len(x)//HOP; return 20*np.log10(np.sqrt((x[:n*HOP].reshape(n,HOP)**2).mean(1))+1e-6)
def check(path,s):
    """音を s 秒から流すと途中から始まるか。戻り値: (途中か, 近くの音の頭・切れ目の候補)"""
    x=pcm(path)
    if len(x)<SR//2: return False,[]
    db=rms(x); pk=np.percentile(db,98); k=int(round(s*SR/HOP))
    if pk<-45: return False,[]                       # ほぼ無音の素材
    pre,post=db[max(0,k-7):k],db[k:k+12]
    if s<=0.03 or not len(pre) or not len(post): return False,[]
    # すぐ前（0.07秒）が静かなら音の切れ目。曲は拍の頭でも「途中から」に聞こえるので、拍に合っているだけでは通さない（021 の Happy Cat 1.2秒）
    mid=pre.max()>pk-12 and post.max()>pk-14
    # 候補: 0.05秒ごとの平均が前より8dB以上上がる所の直前（静かな切れ目のほうを優先）
    c=[]
    for j in range(5,len(db)-8):
        a,b=db[j-4:j].max(),db[j:j+5].max()
        if b>pk-12 and b-a>=8 and (not c or j-c[-1][0]>15): c.append((j,b-a))
    n=np.argmax(db>pk-20)                            # 素材の最初の音
    c=[(int(n),99)]+[z for z in c if z[0]>n+15 and db[z[0]-7:z[0]-1].max()<=pk-12]   # 前が静かな所だけ
    near=sorted(c,key=lambda z:abs(z[0]-k))[:4]
    return mid,sorted(max(0.0,round(float(j*HOP/SR-0.04),2)) for j,_ in near)
def main():
    C={x['id']:x for x in json.load(open('assets/memes/catalog.json',encoding='utf-8'))}
    items=[]; only='--mid' in sys.argv
    for a in [z for z in sys.argv[2:] if not z.startswith('--')]:
        m=re.match(r'(m\d+)@([\d.]+)\+([\d.]+)$',a)
        if m: items.append((a,m[1],float(m[2]),float(m[3]))); continue
        s=json.load(open(a,encoding='utf-8'))
        for n,b in enumerate(s['beats'],1):
            for x in b['actors']:
                if x.get('mute') or x.get('sound'): continue
                items.append((f"{s['id'][:3]} 場面{n} {b.get('tag','')}",x['id'],float(x.get('snd_ss',x.get('ss',0))),b['dur']-x.get('at',0)))
    rows=[]
    for name,i,ss,dur in items:
        path='assets/memes/'+C[i]['file']; x=pcm(path); sec=len(x)/SR; db=rms(x) if len(x) else np.array([-120.]); pk=np.percentile(db,98)
        mid,near=check(path,ss)
        print(f"{'★途中' if mid else '  ok  '} {name} {i} 音の始まり={ss} 長さ{sec:.1f}"+(f" 候補: {near}" if mid else ''))
        if only and not mid: continue
        show=min(sec,max(ss+dur+0.6,4)); w=int(show*PX)
        sp=Image.new('RGB',(1400,170),'white'); d=ImageDraw.Draw(sp); d.text((4,2),f"{name} {i} {C[i]['name'][:24]} ss={ss} {'★途中' if mid else ''}",fill='red' if mid else 'black',font=f)
        if len(x)>1024:
            N=512; fr=np.lib.stride_tricks.sliding_window_view(x[:int(show*SR)],N)[::SR//PX]*np.hanning(N)
            S=20*np.log10(np.abs(np.fft.rfft(fr,axis=1))[:,:160]+1e-4); S=np.clip((S-S.max()+65)/65,0,1); im=Image.fromarray((255-255*S.T[::-1]).astype(np.uint8)).resize((min(S.shape[0],1390),90)); sp.paste(im,(4,22))
            for t in range(len(db)):
                X=4+t*HOP/SR*PX
                if X>1395: break
                hgt=max(0,(db[t]-pk+45)/45)*42; d.line([X,158,X,158-hgt],fill=(90,90,90))
        for s2 in range(int(show)+1): d.text((4+s2*PX,157),str(s2),fill='gray',font=ImageFont.truetype(FONT_LABEL,11)); 
        d.line([4+ss*PX,20,4+ss*PX,160],fill='red',width=2); d.line([4+(ss+dur)*PX,20,4+(ss+dur)*PX,160],fill='blue',width=2)
        rows.append(sp)
    if not rows: print('途中から始まる場面なし'); return
    sh=Image.new('RGB',(1400,172*len(rows)),'white')
    for k,r in enumerate(rows): sh.paste(r,(0,172*k))
    sh.save(sys.argv[1],quality=85)
if __name__=='__main__': main()
