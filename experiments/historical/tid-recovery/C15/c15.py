"""Numerical fidelity only: IAAFT is not an exact exchangeable null."""
import hashlib
import json
import platform
import sys
from pathlib import Path
import numpy as np
from scipy.signal import butter,sosfiltfilt
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'C14'))
import c14
BASE=20261203
B=20
N=8192
def digest(x):return hashlib.sha256(np.asarray(x,dtype='<f8').tobytes()).hexdigest()
def amplitude(x):return abs(np.fft.rfft(x-x.mean()))
def relative_error(x,y):
    a=amplitude(x);return float(np.linalg.norm(amplitude(y)-a)/np.linalg.norm(a))
def surrogate(x,rng):
    x=np.asarray(x,dtype=float)
    if x.ndim!=1 or len(x)<4 or not np.isfinite(x).all() or np.ptp(x)==0:
        raise ValueError('finite nonconstant vector required')
    return c14.F.b.iaaft(x,rng)
def accept(x,ys,errors):
    if len(ys)==0 or len(ys)!=len(errors):return False
    hashes=[digest(y) for y in ys]
    return (len(set(hashes))==len(hashes) and digest(x) not in hashes and
            all(np.array_equal(np.sort(x),np.sort(y)) for y in ys) and
            all(np.isfinite(e) and 0<=e<=.02 for e in errors))
def draw(j,rep):
    seed_class=j if j<4 else 0
    x=c14.F.CLASSES[seed_class][1](np.random.default_rng(np.random.SeedSequence([BASE,seed_class,rep])))
    if j==4:
        sos=butter(4,[20,300],fs=4096,btype='bandpass',output='sos')
        x=sosfiltfilt(sos,x);x=x/np.sqrt(np.mean(x*x))
    return x
def main():
    rows=[];freq=np.fft.rfftfreq(N,1/4096)
    bands=[(freq<20),(freq>=20)&(freq<=300),(freq>300)]
    for j,name in enumerate([k for k,_ in c14.F.CLASSES]+['bandpass_white']):
        for rep in range(4):
            x=draw(j,rep)
            a=amplitude(x);ys=[];errors=[];details=[]
            for k in range(B):
                y,e,i=surrogate(x,np.random.default_rng(np.random.SeedSequence([BASE,100,j,rep,k])))
                actual=relative_error(x,y)
                if abs(actual-e)>1e-14:raise ValueError('kernel error mismatch')
                b=amplitude(y)
                ys.append(y);errors.append(e)
                details.append(dict(k=k,sha256=digest(y),error=e,iterations=i,
                    marginal_equal=bool(np.array_equal(np.sort(x),np.sort(y))),
                    band_errors=[float(np.linalg.norm((b-a)[m])/np.linalg.norm(a[m])) for m in bands],
                    out_of_band_energy_fraction=float(np.sum(b[~bands[1]]**2)/np.sum(b**2))))
            rows.append(dict(process=name,rep=rep,input_sha256=digest(x),accepted=accept(x,ys,errors),
                input_out_of_band_energy_fraction=float(np.sum(a[~bands[1]]**2)/np.sum(a**2)),surrogates=details))
    Path('result.json').write_text(json.dumps(dict(case='C15',base=BASE,B=B,N=N,python=platform.python_version(),
        numpy=np.__version__,rows=rows,inference='NONE'),sort_keys=True,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
