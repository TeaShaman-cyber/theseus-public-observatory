"""Finite discrete Haar-leader pilot, not continuum multifractal certification."""
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cases/C06.NVaSdXXU"))
import factorial as f
import calibration as c

Q = f.Q
NS = (512, 8192)
B = 39
COMMON = (16, 32, 64)


def leaders(profile):
    """L1-normalized Haar detail suprema on 3 adjacent dyadic cells.

    Recursively aggregate all observed descendants within each cell, then
    take the neighborhood maximum. No boundary padding.
    """
    x = np.asarray(profile, dtype=float)
    if x.ndim != 1 or len(x) < 8 or len(x) & (len(x)-1) or not np.isfinite(x).all():
        raise ValueError("finite dyadic profile required")
    previous = np.zeros(len(x))
    means = x
    out = {}
    for j in range(1, len(x).bit_length()):
        left, right = means[::2], means[1::2]
        detail = abs(left-right)/2
        previous = np.maximum(detail, previous.reshape(-1, 2).max(axis=1))
        means = (left+right)/2
        out[2**j] = np.maximum.reduce([previous[:-2], previous[1:-1], previous[2:]])
    return out


def log_fluct(x, scales):
    x = np.asarray(x, dtype=float)
    a = leaders(np.cumsum(x-x.mean()))
    rows = []
    for s in scales:
        v = a[s]
        if len(v) < 6 or not np.all(np.isfinite(v)&(v>0)):
            raise ValueError("insufficient or nonpositive leaders")
        logv = np.log(v)
        rows.append([logv.mean() if q == 0 else
                     (np.logaddexp.reduce(q*logv)-np.log(len(v)))/q for q in Q])
    return np.array(rows)


def metrics(logs, scales):
    t = np.log(scales)
    h, intercept = np.polyfit(t, logs, 1)
    rss = np.sum((logs-t[:,None]*h-intercept)**2,axis=0)
    tss = np.sum((logs-logs.mean(axis=0))**2,axis=0)
    r2 = 1-rss/tss
    out = {}
    for label, bound in [('narrow',.5),('moderate',2.),('wide',4.)]:
        mask=abs(Q)<=bound
        out[label+'_h']=float(h[mask][0]-h[mask][-1])
        out[label+'_alpha']=f.width(Q[mask],h[mask])
        out[label+'_min_r2']=float(r2[mask].min())
    return out


def estimate(x, scales):
    return metrics(log_fluct(x,scales),scales)


def rank_p(obs, perms):
    return (1+sum(v>=obs for v in perms))/(len(perms)+1)


def both(x, scales):
    logs={'wl':log_fluct(x,scales),'mfdfa':np.log(f.fluct(x,scales,Q,2))}
    return {name:{'common':metrics(a[:3],COMMON),'adaptive':metrics(a,scales)}
            for name,a in logs.items()}


def main():
    rows=[]
    for j,(name,make) in enumerate(f.CLASSES):
        for rep in range(32):
            full=make(np.random.default_rng(np.random.SeedSequence([c.BASE,j,rep])))
            for n in NS:
                x=full[:n]
                scales=[2**i for i in range(4,10) if 2**i<=min(512,n//8)]
                orig=both(x,scales)
                perms=[]
                digest=hashlib.sha256(x.astype('<f8').tobytes())
                for k in range(B):
                    seed=[c.BASE,100,j,rep,k]+([n] if n==512 else [])
                    y=f.shuffle(x,np.random.SeedSequence(seed))
                    digest.update(y.astype('<f8').tobytes())
                    perms.append(both(y,scales))
                ranks={}
                for method in orig:
                    ranks[method]={}
                    for grid,vals in orig[method].items():
                        ranks[method][grid]={key:rank_p(v,[p[method][grid][key] for p in perms])
                                             for key,v in vals.items() if not key.endswith('r2')}
                rows.append(dict(process=name,rep=rep,n=n,scales=scales,observed=orig,
                                 surrogates=perms,p=ranks,input_sha256=digest.hexdigest()))
    result=dict(case='C11',python=platform.python_version(),numpy=np.__version__,B=B,
                seed=c.BASE,rows=rows,inference='NONE',method='finite-resolution Haar leaders on centered profile')
    Path('result.json').write_text(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':
    main()
