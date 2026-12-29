import subprocess,wave,numpy as np
from PIL import Image
G='/mnt/project-files/afiliado/guias/geladeira-velha/tiktok/foto-%d.jpg'
W,H,F=1080,1920,30
im=[Image.open(G%k).convert('RGB') for k in range(1,7)]
def dur(k):
    w=wave.open(f'a/t{k}.wav');return w.getnframes()/w.getframerate()
gap=.15; D=[dur(k)+.45 for k in range(6)]; D[5]+=.5
Y=im[1].getpixel((20,1700)); C=im[3].getpixel((80,810))
ease=lambda x:1-(1-min(max(x,0),1))**3
# (y0,y1,destino,inicio)
B={1:[(1110,1210,0,.1),(1220,1410,0,.9),(1420,1580,0,1.6)],2:[(1110,1210,0,.1),(1220,1410,0,1.0),(1420,1580,0,2.6)],
   4:[(440,1000,0,.1),(1010,1575,0,D[4]*.46)],5:[(490,830,0,0),(1470,1590,-290,.15),(840,970,0,2.2),(980,1100,0,2.6)]}
ROW=[(640,795,.2),(820,975,.9),(1000,1155,1.6),(1180,1335,2.3)]
FOTO={0:[(66,266,520,846),(560,266,1014,846)],1:[(66,266,1014,1086)],2:[(66,266,1014,1086)]}
def cena(k,t):
    b=im[k]; o=b.copy(); p=t/D[k]
    for (x0,y0,x1,y1) in FOTO.get(k,[]):
        z=1+.07*p; w,h=(x1-x0)/z,(y1-y0)/z; cx,cy=(x0+x1)/2,(y0+y1)/2
        # so o miolo branco, sem tocar nos cantos arredondados
        i=24; c=b.crop((x0+i,y0+i,x1-i,y1-i)); cw,ch=c.size
        q=c.transform((cw,ch),Image.AFFINE,(1/z,0,cw/2*(1-1/z),0,1/z,ch/2*(1-1/z)),Image.BICUBIC); o.paste(q,(x0+i,y0+i))
    for (y0,y1,dy,ini) in B.get(k,[]): o.paste(Y,(0,y0,W,y1))
    for (y0,y1,dy,ini) in B.get(k,[]):
        e=ease((t-ini)/.35)
        if t<ini: continue
        faixa=b.crop((0,y0,W,y1)); off=int((1-e)*60)
        bg=Image.new('RGB',faixa.size,Y); faixa=Image.blend(bg,faixa,e)
        o.paste(faixa.crop((0,0,W,y1-y0-off if off else y1-y0)),(0,y0+dy+off))
    if k==3:
        for y0,y1,ini in ROW:
            x=int(90+900*ease((t-ini)/.8))
            if x<990:o.paste(C,(x,y0,990,y1))
    return o
tot=sum(D); st=np.cumsum([0]+D); T=.28
p=subprocess.Popen(f'ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s {W}x{H} -r {F} -i - -c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p v.mp4'.split(),stdin=subprocess.PIPE)
for n in range(int(tot*F)):
    t=n/F; k=min(int(np.searchsorted(st,t,'right'))-1,5); u=t-st[k]; f=cena(k,u)
    if k and u<T:
        e=ease(u/T); a=cena(k-1,D[k-1]); x=int(W*(1-e)); g=Image.new('RGB',(W,H)); g.paste(a,(x-W,0)); g.paste(f,(x,0)); f=g
    p.stdin.write(f.tobytes())
p.stdin.close();p.wait()
subprocess.run(['python3','/home/claude/pedal-em-oferta/reels/musica.py','m.wav',str(tot),'2'],check=True)
inp=[];fl=[]
for k in range(6):
    inp+=['-i',f'a/t{k}.wav'];ms=int((st[k]+gap)*1000);fl.append(f'[{k}:a]adelay={ms}|{ms}[v{k}]')
fl+=[''.join(f'[v{k}]' for k in range(6))+f'amix=inputs=6:normalize=0,apad,atrim=0:{tot}[z]','[z]asplit[z1][sc]','[6:a]volume=0.22[mu]','[mu][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md]','[z1][md]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]']
subprocess.run(['ffmpeg','-v','error','-y']+inp+['-i','m.wav','-i','v.mp4','-filter_complex',';'.join(fl),'-map','7:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k','-ar','44100','-shortest','-movflags','+faststart','out.mp4'],check=True)
print(tot,D)
