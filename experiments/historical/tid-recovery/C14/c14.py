"""Prospective control qualification; no physical hypothesis inference."""
import hashlib
import json
import platform
import sys
from pathlib import Path
import numpy as np
import pywt
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'C13'))
import c13 as prev
BASE=20261202
B=39
S=prev.prev.SCALES
T=prev.prev.T
F=prev.prev.old.f
Q=np.array([-.5,0.,.5])
N=8192
def draw(j,rep,k=None):
    seed=[BASE,j,rep] if k is None else [BASE,200,j,rep,k]
    return F.CLASSES[j][1](np.random.default_rng(np.random.SeedSequence(seed)))
def estimate(x):
    x=np.asarray(x,dtype=float)
    if x.shape!=(N,) or not np.isfinite(x).all() or np.ptp(x)==0:
        raise ValueError('complete nonconstant series required')
    y=np.cumsum(x-x.mean())
    out={}
    for name in ('db2','db3'):
        a=prev.bank(y,name)
        v=[a[s][np.isfinite(a[s])] for s in S]
        if any(not np.all(z>0) for z in v):raise ValueError('nonpositive leaders')
        out[name]=prev.prev.stats([np.log(z) for z in v],T)['moment']
    h=np.polyfit(T,np.log(F.fluct(x,S,Q,2)),1)[0]
    out['mfdfa']=float(h[0]-h[-1])
    if not all(np.isfinite(v) for v in out.values()):raise ValueError('nonfinite contrast')
    return out
def rank(x,ys):
    if len(ys)==0 or not np.isfinite([x,*ys]).all():raise ValueError('finite nonempty ranks required')
    return (1+sum(y>=x for y in ys))/(1+len(ys))
def add_hash(digest,x):
    digest.update(x.astype('<f8').tobytes())
def main():
    rows=[]
    for j,(name,_) in enumerate(F.CLASSES):
        for rep in range(32):
            x=draw(j,rep);a=estimate(x)
            d=hashlib.sha256();add_hash(d,x)
            sh=[];mo=[]
            for k in range(B):
                y=F.shuffle(x,np.random.SeedSequence([BASE,100,j,rep,k]))
                add_hash(d,y);sh.append(estimate(y))
            model_hash=None
            if j==2:
                md=hashlib.sha256();add_hash(md,x)
                for k in range(B):
                    y=draw(j,rep,k);add_hash(md,y);mo.append(estimate(y))
                model_hash=md.hexdigest()
            p={kind:{key:rank(v,[s[key] for s in values]) for key,v in a.items()}
               for kind,values in [('shuffle',sh),('model',mo)] if values}
            rows.append(dict(process=name,rep=rep,observed=a,shuffle=sh,model=mo,p=p,
                             shuffle_input_sha256=d.hexdigest(),model_input_sha256=model_hash))
    r=dict(case='C14',base=BASE,B=B,N=N,scales=S.tolist(),python=platform.python_version(),
           numpy=np.__version__,pywavelets=pywt.__version__,rows=rows,inference='NONE')
    Path('result.json').write_text(json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
if __name__=='__main__':main()
