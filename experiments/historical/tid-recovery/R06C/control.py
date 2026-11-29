"""Prospective injection sensitivity pilot on one known detector record."""
import hashlib
import io
import json
import math
import sys
from pathlib import Path
import h5py
import numpy as np
from scipy.signal.windows import tukey

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'R05L'))
import long
FS=long.FS
OFFSETS=tuple(range(-480,-224,8))
RHOS=(0,4,8,12,16,24,32)
TEMPLATE_SHA='ed49c3e83f90e70ac85386f183031b7de3d3d6aa78e75a7d284e5a53a5cc0b76'

def template():
    raw=(HERE/'template.txt').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=TEMPLATE_SHA:raise ValueError('template mismatch')
    t,h=np.loadtxt(io.BytesIO(raw)).T
    if not np.all(np.isfinite([t,h])) or not np.all(np.diff(t)>0):raise ValueError('template grid')
    grid=np.arange(8*FS)/FS-4-.4
    return np.interp(grid,t,h*tukey(len(h),.1),left=0.,right=0.)

def inner(a,b,p):
    f=np.fft.rfftfreq(len(a),1/FS)
    mask=(f>=20)&(f<=300)
    p8=np.interp(f,np.fft.rfftfreq(4*FS,1/FS),p)
    return float(4*FS/len(a)*np.sum((np.fft.rfft(a)[mask].conj()*np.fft.rfft(b)[mask]).real/p8[mask])/FS**2)

def scaled(h,p,rho):
    norm=math.sqrt(inner(h,h,p))
    if not norm>0:raise ValueError('zero template norm')
    return h*(rho/norm)

def project(x,h,p):return inner(x,h,p)/math.sqrt(inner(h,h,p))

def metrics(x):
    a=long.r05.c14.estimate(x)
    h=np.polyfit(np.log(long.r05.SCALES),np.log(long.r05.c14.F.fluct(x,long.r05.SCALES,long.r05.Q,2)),1)[0]
    a['mfdfa_wide_alpha']=long.r05.c14.F.width(long.r05.Q,h)
    return a

def main():
    receipt=json.loads((ROOT/'R05L/source-receipt.json').read_text())['sources'][0]
    source=Path(sys.argv[1]).read_bytes()
    if receipt.get('status')!='COMPLETE' or len(source)!=receipt['bytes'] or hashlib.sha256(source).hexdigest()!=receipt['sha256']:
        raise ValueError('source mismatch')
    with h5py.File(io.BytesIO(source),'r') as f:
        x=f['strain/Strain'][:];start=int(f['meta/GPSstart'][()]);dq=f['quality/simple/DQmask'][:];inj=f['quality/injections/Injmask'][:]
        if start!=receipt['gps_start'] or f['meta/Detector'][()]!=b'L1' or f['meta/Duration'][()]!=4096 or x.shape!=(4096*FS,) or f['strain/Strain'].attrs['Xspacing']!=1/FS:raise ValueError('metadata mismatch')
    t=math.floor(receipt['gps'])
    blocks=[long.extract(x,dq,inj,start,t,a,b) for a,b in long.TRAIN]
    p=long.psd(blocks);h=template()
    rows=[]
    for o in OFFSETS:
        raw=long.extract(x,dq,inj,start,t,o-4,o+4)
        ref=project(raw,h,p);items=[]
        for rho in RHOS:
            s=scaled(h,p,rho);v=raw+s
            delta=project(v,h,p)-ref
            if abs(delta-rho)>1e-10:raise ValueError('injection projection mismatch')
            items.append(dict(rho=rho,projection_delta=delta,contrast=metrics(long.whiten(v,p)),sha256=long.r05.hash_array(v)))
        rows.append(dict(offset=o,raw_sha256=long.r05.hash_array(raw),values=items))
    event=metrics(long.whiten(long.extract(x,dq,inj,start,t,-4,4),p))
    base={k:np.array([r['values'][0]['contrast'][k] for r in rows]) for k in event}
    summaries={}
    for k,b in base.items():
        threshold=float(np.quantile(b,.95))
        summaries[k]=dict(event=event[k],background_percentile=float(np.mean(b<event[k])),threshold=threshold,levels=[])
        for i,rho in enumerate(RHOS):
            a=np.array([r['values'][i]['contrast'][k] for r in rows])
            summaries[k]['levels'].append(dict(rho=rho,median_delta=float(np.median(a-b)),increased=int(np.sum(a>b)),above95=int(np.sum(a>threshold))))
    s=summaries['db2']['levels'][RHOS.index(12)]
    out=dict(case='R06-C',source_sha256=receipt['sha256'],template_sha256=TEMPLATE_SHA,psd_sha256=long.r05.hash_array(p),
             rows=rows,summaries=summaries,screen=s['increased']>=24 and s['above95']>=16,inference='NONE')
    Path('result.json').write_text(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
