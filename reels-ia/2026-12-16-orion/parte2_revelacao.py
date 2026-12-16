import cv2,numpy as np,subprocess
from PIL import Image,ImageDraw,ImageFont,ImageFilter
W,H,F,D=1080,1920,30,17.0
src=cv2.imread('/home/claude/fourthday/manual/20261215150000-seestar-teste-60s/m42.jpg')[:1775]
src=cv2.fastNlMeansDenoisingColored(src,None,3,6,7,21)
neb=cv2.medianBlur(src,31)
stars=cv2.subtract(src,neb)
core=cv2.GaussianBlur((cv2.cvtColor(neb,cv2.COLOR_BGR2GRAY)>60).astype(np.uint8)*255,(0,0),14)
stars=cv2.multiply(stars,cv2.cvtColor(255-core,cv2.COLOR_GRAY2BGR),scale=1/255)
h,w=src.shape[:2]; B='/usr/share/fonts/opentype/inter/Inter-Bold.otf'; M='/usr/share/fonts/opentype/inter/Inter-Medium.otf'
def lay(lines,y):
    im=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(im)
    for s,f,sz,g in lines:
        fo=ImageFont.truetype(f,sz); d.text(((W-fo.getlength(s))/2,y),s,font=fo,fill=(255,255,255,255 if f==B else 215)); y+=g
    a=np.array(im)[...,3]; sh=cv2.GaussianBlur(a,(0,0),16)
    ys=np.where(sh.max(1)>0)[0]; y0,y1=ys[0],ys[-1]+1
    return y0,y1,a[y0:y1].astype(np.float32)/255,sh[y0:y1].astype(np.float32)/255*.8
T=[(.5,3.3,lay([('Primeiro, quase nada.',B,66,0)],1330)),
   (3.8,7.2,lay([('Depois aparece',B,66,84),('o que sempre esteve ali.',B,66,0)],1300)),
   (7.7,10.8,lay([('Nebulosa de Órion',B,66,96),('Foto real: @fourthday_ · Seestar S50',M,36,0)],1300)),
   (11.2,14.0,lay([('“…e fez também as estrelas.”',B,62,96),('Gênesis 1:16',M,40,0)],1300)),
   (14.3,17.2,lay([('De que cidade você está',B,62,80),('olhando o céu hoje?',B,62,104),('Comente aqui embaixo',M,42,0)],1260))]
rng=np.random.default_rng(1)
N=[cv2.resize(np.clip(rng.normal(0,1,(H//2,W//2,3))*13+6,0,60).astype(np.uint8),(W,H),interpolation=cv2.INTER_LINEAR) for _ in range(8)]
x=np.arange(256)/255.
ease=lambda u:(lambda v:v*v*(3-2*v))(min(max(u,0),1))
yy=np.linspace(0,1,H)[:,None]; vig=np.repeat(np.repeat((255*(1-.5*np.exp(-((yy-.72)/.13)**2)))[...,None],W,1),3,2).astype(np.uint8)
pad="0.10*sin(2*PI*55*t)*(0.55+0.45*sin(2*PI*.06*t))+0.07*sin(2*PI*82.41*t)*(.6+.4*sin(2*PI*.05*t))+0.05*sin(2*PI*110*t)+0.035*sin(2*PI*164.81*t)*min(t/7\\,1)+0.03*sin(2*PI*246.94*t)*min(t/8\\,1)"
ff=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(F),'-i','-','-f','lavfi','-i',f"aevalsrc='{pad}':s=48000:d={D}",'-af',f'aecho=0.8:0.7:120|260:0.35|0.25,afade=t=in:d=2,afade=t=out:st={D-2.5}:d=2.5,loudnorm=I=-18:TP=-2','-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-shortest','-movflags','+faststart','parte2.mp4'],stdin=subprocess.PIPE)
for n in range(int(D*F)):
    t=n/F; p=ease((t-.6)/7.2)
    z=1.9-.62*ease(t/9) -.1*ease((t-9)/8); s=max(W/w,H/h)*z
    fx,fy=.47*w,.50*h
    A=np.float32([[s,0,W/2-s*fx],[0,s,H*.43-s*fy]])
    fr=cv2.warpAffine(src,A,(W,H),flags=cv2.INTER_CUBIC)
    q=ease((t-2.9)/4.6)
    st=cv2.warpAffine(stars,A,(W,H),flags=cv2.INTER_CUBIC)
    lut=(255*np.clip(x**(1+1.1*(1-q))*q**1.6,0,1)).astype(np.uint8)
    fr=cv2.add(cv2.LUT(fr,lut),cv2.convertScaleAbs(st,alpha=ease((t-.3)/2.2)*(1-q)))
    k=(1-ease((t-1)/7.5))
    if k>0.01: fr=cv2.add(fr,cv2.convertScaleAbs(N[(n//2)%8],alpha=k*min(t/.5,1)))
    fr=cv2.multiply(fr,vig,scale=1/255)
    for a,b,(y0,y1,al,sh) in T:
        o=min(max((t-a)/.45,0),1)*min(max((b-t)/.4,0),1)
        if o>0:
            r=fr[y0:y1].astype(np.float32); r*=(1-sh*o)[...,None]; q=(al*o)[...,None]; fr[y0:y1]=(r*(1-q)+255*q).astype(np.uint8)
    ff.stdin.write(fr.tobytes())
ff.stdin.close();ff.wait()
