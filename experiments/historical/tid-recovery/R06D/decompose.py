"""Paired estimator decomposition; same R06C inputs, not a holdout."""
import hashlib
import io
import json
import math
import sys
from pathlib import Path
import h5py
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
expected=json.loads((HERE/'inputs.json').read_text())
if set(expected)!={'R06C/control.py','R06C/parent-sources.json','R06C/result.json','R06C/result-negative.json'}:raise ValueError('input set mismatch')
for name,digest in expected.items():
    if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise ValueError('input mismatch '+name)
sys.path.insert(0,str(ROOT/'R06C'))
import control as c
Q=np.arange(-5.,5.01,.5)
M=(Q>=-1)&(Q<=1)
def describe(h):
    h=np.asarray(h)
    width=c.long.r05.c14.F.width
    return dict(h=h.tolist(),D=float(h[9]-h[11]),Dwide=float(h[0]-h[-1]),
                width=width(Q,h),width_q1=width(Q[M],h[M]))
def decomp(x):
    f=c.long.r05.c14
    y=np.cumsum(x-x.mean());out={}
    for name in ('db2','db3'):
        bank=f.prev.bank(y,name)
        logs=[np.log(bank[s][np.isfinite(bank[s])]) for s in f.S]
        if any(not np.isfinite(z).all() or len(z)<6 for z in logs):raise ValueError('bad leaders')
        moments=np.array([[z.mean() if q==0 else (np.logaddexp.reduce(q*z)-np.log(len(z)))/q for q in Q] for z in logs])
        h=np.polyfit(f.T,moments,1)[0]
        out[name]=describe(h);out[name]['c2']=float(np.polyfit(f.T,[z.var() for z in logs],1)[0])
    for name,scales in [('mfdfa',f.S),('wide',c.long.r05.SCALES),('wide_cut',c.long.r05.SCALES[c.long.r05.SCALES<=512])]:
        h=np.polyfit(np.log(scales),np.log(f.F.fluct(x,scales,Q,2)),1)[0]
        out[name]=describe(h)
    return out
def main():
    receipt=c.validate_receipt(json.loads((ROOT/'R05L/source-receipt.json').read_text()))
    source=Path(sys.argv[1]).read_bytes()
    if len(source)!=receipt['bytes'] or hashlib.sha256(source).hexdigest()!=receipt['sha256']:raise ValueError('source mismatch')
    raw=(Path(sys.argv[2])).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=c.TEMPLATE_SHA:raise ValueError('template mismatch')
    h=c.resample_template(*np.loadtxt(io.BytesIO(raw)).T)
    with h5py.File(io.BytesIO(source),'r') as f:
        x=f['strain/Strain'][:];start=int(f['meta/GPSstart'][()]);dq=f['quality/simple/DQmask'][:];inj=f['quality/injections/Injmask'][:]
        if start!=receipt['gps_start'] or f['meta/Detector'][()]!=b'L1' or f['meta/Duration'][()]!=4096 or x.shape!=(4096*c.FS,) or f['strain/Strain'].attrs['Xspacing']!=1/c.FS:raise ValueError('metadata mismatch')
    t=math.floor(receipt['gps'])
    p=c.long.psd([c.long.extract(x,dq,inj,start,t,a,b) for a,b in c.long.TRAIN])
    results=[];maxerr=0.
    for sign,filename in [(1,'result.json'),(-1,'result-negative.json')]:
        old=json.loads((ROOT/'R06C'/filename).read_text())
        if old['psd_sha256']!=c.long.r05.hash_array(p):raise ValueError('PSD mismatch')
        for o,row in zip(c.OFFSETS,old['rows'],strict=True):
            v=c.long.extract(x,dq,inj,start,t,o-4,o+4)
            if o!=row['offset'] or row['raw_sha256']!=c.long.r05.hash_array(v):raise ValueError('background mismatch')
            for rho,item in zip(c.RHOS,row['values'],strict=True):
                u=v+c.scaled(c.polarity(h,sign),p,rho)
                if rho!=item['rho'] or c.long.r05.hash_array(u)!=item['sha256']:raise ValueError('injection mismatch')
                a=decomp(c.long.whiten(u,p))
                for k,z in item['contrast'].items():
                    val=a['wide']['width'] if k=='mfdfa_wide_alpha' else a[k]['D']
                    maxerr=max(maxerr,abs(val-z))
                    if abs(val-z)>1e-10:raise ValueError('metric mismatch')
                results.append(dict(sign=sign,offset=o,rho=rho,metrics=a))
    if len(results)!=448:raise ValueError('coverage mismatch')
    Path('result.json').write_text(json.dumps(dict(case='R06D',q=Q.tolist(),input_hashes=expected,max_original_metric_error=maxerr,rows=results,inference='NONE'),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
if __name__=='__main__':main()
