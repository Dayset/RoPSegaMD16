"""tools/grid_video.py OUT.mp4 -- 4-second video: Buc walking a loop on the road by the spawn, grid geometry.
Each frame is painted cell by cell in the game's order (world-X outer, world-Y inner)
with Buc inserted after the later of the two cells he is between, so terrain in
front of him covers him as in the original composite. Shallow water shimmers by the
decided 2-entry palette swap (entries 2 and 4, every 20 frames); fire, flags and
fountains alternate their two original phases every 12 frames."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from grid_atlas import *  # noqa: E402,F403
from PIL import Image
import subprocess, os
rom=(REPO/'rop-original.gen').read_bytes(); g=Grid(rom); ab=g.ab
allc={(wx,wy):t for wx,wy,t in overworld_cells(ab)}
PAL=np.array(render_tiles.get_palette(rom,10),np.uint8)[:,:3]
kinds={}
def kind(s,d3):
    if (s,d3) not in kinds: kinds[(s,d3)]=anim_kind(g,s,d3)
    return kinds[(s,d3)]
# route: (125,111) W to (119,111), N to (119,108), E to (122,108), S to (122,111)
pts=[(125,111),(119,111),(119,108),(122,108),(122,111)]
path=[pts[0]]
for a,b in zip(pts,pts[1:]):
    dx=np.sign(b[0]-a[0]); dy=np.sign(b[1]-a[1]); p=a
    while p!=b: p=(p[0]+dx,p[1]+dy); path.append(p)
FPC=15                  # frames per cell
PAUSE=15                # standing at the start
N=240
DIRS={(0,-1):0,(1,0):1,(0,1):2,(-1,0):3}      # N E S W (world_get_step_delta)
TPL={0:(8,0),1:(0,1),2:(0,0),3:(8,1)}         # templates 36-39: set base (front 0 / back 8), mirror
WALK=[0,6,1,7]                                 # td_walk
def height(c): return (allc[c]>>13)&7
def state(f):
    if f<PAUSE:
        a,b=path[0],path[1]; return a,b,0.0,False
    k=(f-PAUSE)/FPC; i=min(int(k),len(path)-2); u=min(k-i,1.0)
    return path[i],path[i+1],u,True
cam=None
OUT=sys.argv[1] if len(sys.argv)>1 else str(REPO/'build'/'buc_walk_grid.mp4')
FR=REPO/'build'/'grid_video_frames'
os.makedirs(FR,exist_ok=True)
for f in range(N):
    a,b,u,walking=state(f)
    d=DIRS[(b[0]-a[0],b[1]-a[1])]
    fx=a[0]+(b[0]-a[0])*u; fy=a[1]+(b[1]-a[1])*u
    lift=8*(height(a)+(height(b)-height(a))*u)
    X=16*(fx-fy); Y=8*(fx+fy)-lift
    base,mir=TPL[d]
    pose=base+(WALK[int(u*4)%4] if walking else 0)
    # camera: follows Buc, eased (rubber band)
    tx,ty=X+56-160,Y+96-24-112
    cam=(tx,ty) if cam is None else (cam[0]+(tx-cam[0])*0.25,cam[1]+(ty-cam[1])*0.25)
    cx,cy=int(round(cam[0])),int(round(cam[1]))
    # cells whose frame can reach the window
    near=[(wx,wy,allc[(wx,wy)]) for wx in range(int(fx)-16,int(fx)+17) for wy in range(int(fy)-16,int(fy)+17) if (wx,wy) in allc]
    cl=g.cells(near, 0)
    phase_tile=(f//12)%2
    W,H=320,224
    C=np.zeros((H+256,W+256),np.uint8); pad=128
    ins=max(a,b)        # painter order key: Buc after the later of his two cells
    drawn=False
    def paint(img,m,x,y):
        x-=cx-pad; y-=cy-pad
        x0,y0=max(x,0),max(y,0); x1,y1=min(x+img.shape[1],C.shape[1]),min(y+img.shape[0],C.shape[0])
        if x0>=x1 or y0>=y1: return
        sub=C[y0:y1,x0:x1]; mm=m[y0-y:y1-y,x0-x:x1-x]; sub[mm]=img[y0-y:y1-y,x0-x:x1-x][mm]
    for wx,wy,h,parts in cl:
        Xc,Yc=16*(wx-wy),8*(wx+wy)
        for i,(s,d3,lev) in enumerate(parts):
            ss=s
            if i==len(parts)-1 and phase_tile and kind(s,d3)=='tile':
                pr=ab.props(s); ss=s+1 if (pr>>9)&1 else s-1
            img,m=g.call(ss,d3)
            for dy in g.lifts(s,lev,i==len(parts)-1,h):
                paint(img,m,Xc,Yc-dy)
        if (wx,wy)==ins:
            img,m=g.call(0x180+pose,mir); paint(img,m,int(round(X)),int(round(Y))-14); drawn=True
    assert drawn
    frame=C[pad:pad+H,pad:pad+W]
    # shallow-water palette swap on shallow tiles (count(4) >= count(1), any blue)
    t=frame.reshape(28,8,40,8).transpose(0,2,1,3).reshape(28,40,64)
    blue=np.isin(t,[1,2,4]).any(2); sh=blue&((t==4).sum(2)>=(t==1).sum(2))
    rgb=PAL[frame].copy()
    if (f//20)%2:
        p2=PAL.copy(); p2[[2,4]]=p2[[4,2]]
        alt=p2[frame]; mask=np.repeat(np.repeat(sh,8,0),8,1); rgb[mask]=alt[mask]
    Image.fromarray(rgb).resize((960,672),Image.NEAREST).save(FR/('%03d.png'%f))
    if f%40==0: print('frame',f,flush=True)
subprocess.run(['ffmpeg','-y','-loglevel','error','-framerate','60','-i',str(FR/'%03d.png'),'-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',OUT],check=True)
print('done', OUT, os.path.getsize(OUT))
