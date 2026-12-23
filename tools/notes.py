"""Contact sheet of the pace-note icons, each beside the corner that the stage path has ahead of the car.
usage: notes.py RUN RAM PATH_START COUNT OUT.png [STEP]"""
import math,re,struct,sys
from pathlib import Path
from PIL import Image,ImageDraw
run,ram,start,n,out=Path(sys.argv[1]),sys.argv[2],int(sys.argv[3],0),int(sys.argv[4]),sys.argv[5]
step=int(sys.argv[6]) if len(sys.argv)>6 else 50
raw=open(ram,"rb").read();c=[struct.unpack_from("<3f",raw,start+32*k)[::2] for k in range(n)]
g=[0.0]
for a,b in zip(c,c[1:]):g.append(g[-1]+math.dist(a,b))
head=[math.atan2(b[1]-a[1],b[0]-a[0]) for a,b in zip(c,c[1:])]
turn=[math.degrees(math.remainder(b-a,math.tau)) for a,b in zip(head,head[1:])]   # + is right (x right, z towards viewer)
corners=[];i=0
while i<len(turn):
    if abs(turn[i])<1.5:i+=1;continue
    s=turn[i]>0;j=i;t=0
    while j<len(turn) and (turn[j]>0)==s and abs(turn[j])>=1.0:t+=turn[j];j+=1
    if abs(t)>=12:corners.append((g[i+1],g[min(j+1,n-1)],t,min(math.radians(1) and (g[k+1]-g[k])/math.radians(abs(turn[k])) for k in range(i,j))))
    i=j
for k,(a,b,t,r) in enumerate(corners):print(f"{k:3d} {a:5.0f}-{b:5.0f} m {'R' if t>0 else 'L'} {abs(t):4.0f} deg, tightest radius {r:4.0f} m")
cells=[]
for line in (run/"pilot.txt").read_text().splitlines():
    m=re.match(r"(\d+) m (\d+) v",line)
    if not m or int(m[1])%step:continue
    f=run/f"frame_{int(m[1]):05d}.ppm"
    if not f.exists():continue
    d=int(m[2]);ahead=[x for x in corners if x[1]>d+3][:2]
    im=Image.open(f).convert("RGB");w,h=im.size
    cell=Image.new("RGB",(150,96),"black");cell.paste(im.crop((int(w*.42),0,int(w*.58),int(h*.17))).resize((90,80)),(0,16));q=ImageDraw.Draw(cell)
    q.text((2,2),f"{m[1]}  {d} m",fill="yellow")
    for y,x in enumerate(ahead):q.text((93,22+y*30),f"{'R' if x[2]>0 else 'L'}{abs(x[2]):.0f} r{x[3]:.0f}\n@{x[0]-d:+.0f}m",fill="white")
    cells.append(cell)
s=Image.new("RGB",(150*10,96*-(-len(cells)//10)))
for k,x in enumerate(cells):s.paste(x,(k%10*150,k//10*96))
s.save(out)
