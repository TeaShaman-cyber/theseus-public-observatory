"""Matched finite-resolution diagnostics of moment and log-cumulant slopes."""
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pywt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "C11"))
import leader_pilot as old

SCALES = np.array([16,32,64,128,256,512])
T = np.log(SCALES)
B = 39

def step(x, wavelet):
    if wavelet == 'haar':
        return (x[::2]+x[1::2])/2, (x[::2]-x[1::2])/2
    w = pywt.Wavelet(wavelet)
    a = np.full(len(x)//2,np.nan)
    d = a.copy()
    if len(x) >= w.dec_len:
        z = np.lib.stride_tricks.sliding_window_view(x,w.dec_len)[::2]
        a[:len(z)] = z @ np.array(w.dec_lo[::-1])/np.sqrt(2)
        d[:len(z)] = z @ np.array(w.dec_hi[::-1])/np.sqrt(2)
    return a,d

def filtered_leaders(x,wavelet):
    x=np.asarray(x,dtype=float)
    if x.ndim!=1 or len(x)<8 or len(x)&(len(x)-1) or not np.isfinite(x).all():
        raise ValueError("finite dyadic profile required")
    a=x
    previous=np.zeros(len(x))
    out={}
    for j in range(1,len(x).bit_length()):
        a,d=step(a,wavelet)
        previous=np.maximum(abs(d),previous.reshape(-1,2).max(axis=1))
        out[2**j]=np.maximum.reduce([previous[:-2],previous[1:-1],previous[2:]])
    return out

def stats(logs,t):
    if any(len(v)<6 or not np.isfinite(v).all() for v in logs):
        raise ValueError("insufficient finite log leaders")
    means=np.array([v.mean() for v in logs])
    variances=np.array([v.var() for v in logs])
    c1=float(np.polyfit(t,means,1)[0])
    c2=float(np.polyfit(t,variances,1)[0])
    def h(q):
        if q==0:return c1
        # Centered log moment, with stable evaluation near q=0.
        v=np.array([m+np.log1p(np.expm1(q*(z-m)).mean())/q
                    for z,m in zip(logs,means)])
        return float(np.polyfit(t,v,1)[0])
    return dict(c1=c1,c2=c2,local=-.5*c2,moment=h(-.5)-h(.5),
                tiny=(h(-.0001)-h(.0001))/.0002,
                left=h(-.5)-c1,right=c1-h(.5),
                log_variances=variances.tolist(),counts=[len(v) for v in logs])

def analyse(x):
    out={}
    for profile,y in [('raw',x),('integrated',np.cumsum(x-x.mean()))]:
        a=filtered_leaders(y,'haar')
        b=filtered_leaders(y,'db4')
        masks=[np.isfinite(b[s]) for s in SCALES]
        for label,values in [('haar_full',[a[s] for s in SCALES]),
                             ('haar_matched',[a[s][m] for s,m in zip(SCALES,masks)]),
                             ('db4',[b[s][m] for s,m in zip(SCALES,masks)])]:
            if any(not np.all(v>0) for v in values):
                raise ValueError("nonpositive leaders")
            out[profile+'_'+label]=stats([np.log(v) for v in values],T)
    return out

def main():
    rows=[]
    for i in range(32):
        x=old.f.CLASSES[3][1](np.random.default_rng(np.random.SeedSequence([old.c.BASE,3,i])))
        a=analyse(x)
        h=hashlib.sha256(x.astype('<f8').tobytes())
        sur=[]
        for k in range(B):
            y=old.f.shuffle(x,np.random.SeedSequence([old.c.BASE,100,3,i,k]))
            h.update(y.astype('<f8').tobytes())
            sur.append(analyse(y))
        p={name:{key:old.rank_p(v[key],[s[name][key] for s in sur])
                 for key in ('moment','local')} for name,v in a.items()}
        rows.append(dict(rep=i,observed=a,surrogates=sur,p=p,input_sha256=h.hexdigest()))
    result=dict(case='C12',python=platform.python_version(),numpy=np.__version__,
                pywavelets=pywt.__version__,scales=SCALES.tolist(),B=B,rows=rows,
                inference='NONE')
    Path('result.json').write_text(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')

if __name__=='__main__':
    main()
