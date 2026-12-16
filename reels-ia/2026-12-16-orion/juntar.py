import re,cv2,numpy as np,subprocess
s=open('r.py').read()
pre=s[:s.index('T=[')]; exec(pre)
ease=lambda u:(lambda v:v*v*(3-2*v))(min(max(u,0),1))
def lay2(l,y): return lay(l,y)
TX=[(.15,2.35,lay([('Você olha para cá',B,68,86),('e acha que não tem nada.',B,68,0)],400)),
    (3.0,5.0,lay([('Essa lente discorda.',B,68,0)],330)),
    (.15,6.6,lay([('Cena ilustrativa feita com IA',M,36,0)],1560))]
cap=cv2.VideoCapture('a.mp4'); A=[]
while True:
    ok,f=cap.read()
    if not ok: break
    A.append(f)
cap=cv2.VideoCapture('parte2.mp4'); 
X0,X1=8.0,8.7; off=.25; END=X0+17-off; N=int(END*30)
for _ in range(int(off*30)): cap.read()
ff=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1080x1920','-r','30','-i','-','-ss','0.3','-i','a.mp4','-i','pad.wav','-filter_complex',f'[1:a]volume=7dB,alimiter=limit=0.35,afade=t=out:st=6.3:d=1.4,apad[a];[2:a]volume=0.8[b];[a][b]amix=inputs=2:normalize=0:duration=shortest,loudnorm=I=-16:TP=-1.5[o]','-map','0:v','-map','[o]','-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-b:a','160k','-t',f'{END}','-movflags','+faststart','final.mp4'],stdin=subprocess.PIPE)
for n in range(N):
    t=n/30; f1=f2=None
    if t<X1:
        f1=A[min(int((t+.3)*24),len(A)-1)].copy()
        z=1+4.2*max(0,(t-6.5)/(X1-6.5))**2
        if z>1.001:
            k=min((z-1)/1.5,1); cx,cy=540,620
            tx,ty=cx,cy+(700-620)*k
            f1=cv2.warpAffine(f1,np.float32([[z,0,tx-z*cx],[0,z,ty-z*cy]]),(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
        for a,b,(y0,y1,al,sh) in TX:
            o=min(max((t-a)/.25,0),1)*min(max((b-t)/.3,0),1)
            if o>0:
                r=f1[y0:y1].astype(np.float32)*(1-sh*o)[...,None]; q=(al*o)[...,None]; f1[y0:y1]=(r*(1-q)+255*q).astype(np.uint8)
    if t>=X0:
        ok,f2=cap.read()
        if not ok: f2=last
        last=f2
    if f1 is not None and f2 is not None:
        u=ease((t-X0)/(X1-X0)); fr=cv2.addWeighted(f1,1-u,f2,u,0)
    else: fr=f1 if f2 is None else f2
    ff.stdin.write(fr.tobytes())
ff.stdin.close();ff.wait();print(END)
