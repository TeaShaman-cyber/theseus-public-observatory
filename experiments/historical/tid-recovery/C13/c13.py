"""Finite-support leader diagnostic, not continuum wavelet certification."""
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pywt

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'C12'))
import c12 as prev

FIR={'d1':np.array([1.,1.,-2.])/4,'d2':np.array([1.,-2.,1.])/4}
NAMES=('haar','db2','db3','db4','d1','d2')
BASES=(20261130,20261201)
B=39

def diagnostic(x,name):
    a=np.asarray(x,dtype=float)
    if a.ndim!=1 or len(a)<8 or len(a)&(len(a)-1) or not np.isfinite(a).all():
        raise ValueError('finite dyadic input required')
    previous=np.zeros(len(a))
    out={}
    for j in range(1,len(a).bit_length()):
        d=np.full(len(a)//2,np.nan)
        if len(a)>=3:
            z=np.lib.stride_tricks.sliding_window_view(a,3)[::2]
            d[:len(z)]=abs(z@FIR[name])
        previous=np.maximum(d,previous.reshape(-1,2).max(axis=1))
        a=(a[::2]+a[1::2])/2
        out[2**j]=np.maximum.reduce([previous[:-2],previous[1:-1],previous[2:]])
    return out

def bank(x,name):
    return diagnostic(x,name) if name in FIR else prev.filtered_leaders(x,name)

def identity_error(x):
    a=x.copy()
    err=[]
    for j in range(1,len(x).bit_length()):
        left,right=a[::2],a[1::2]
        detail=abs(left-right)/2
        err.append(float(np.max(abs(detail-.2*(left+right)))))
        a=(left+right)/2
    return max(err)

def analyse(y):
    banks={name:bank(y,name) for name in NAMES}
    masks={s:np.logical_and.reduce([np.isfinite(banks[n][s]) for n in NAMES]) for s in prev.SCALES}
    out={}
    for name in NAMES:
        for mode in ('native','matched'):
            v=[banks[name][s][np.isfinite(banks[name][s]) if mode=='native' else masks[s]] for s in prev.SCALES]
            if any(not np.all(a>0) for a in v):
                raise ValueError('nonpositive leaders')
            stats=prev.stats([np.log(a) for a in v],prev.T)
            out[name+'_'+mode]=dict(moment=stats['moment'],local=stats['local'],counts=stats['counts'])
    return out

def main():
    rows=[]
    make=prev.old.f.CLASSES[3][1]
    for base in BASES:
        for rep in range(32):
            x=make(np.random.default_rng(np.random.SeedSequence([base,3,rep])))
            y=np.cumsum(x-x.mean())
            a=analyse(y)
            shifted=analyse(y+x.mean()*np.arange(len(x)))
            digest=hashlib.sha256(x.astype('<f8').tobytes())
            sur=[]
            for k in range(B):
                z=prev.old.f.shuffle(x,np.random.SeedSequence([base,100,3,rep,k]))
                digest.update(z.astype('<f8').tobytes())
                sur.append(analyse(np.cumsum(z-z.mean())))
            p={name:prev.old.rank_p(v['moment'],[s[name]['moment'] for s in sur]) for name,v in a.items()}
            rows.append(dict(base=base,rep=rep,observed=a,shifted=shifted,surrogates=sur,p=p,input_sha256=digest.hexdigest(),raw_haar_identity_error=identity_error(x)))
    r=dict(case='C13',python=platform.python_version(),numpy=np.__version__,pywavelets=pywt.__version__,B=B,scales=prev.SCALES.tolist(),rows=rows,inference='NONE')
    Path('result.json').write_text(json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')

if __name__=='__main__':
    main()
