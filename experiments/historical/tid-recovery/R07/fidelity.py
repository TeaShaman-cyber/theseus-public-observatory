"""R07 numerical qualification only. No statistical inference."""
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
BOUND=json.loads((HERE/'inputs.json').read_text())
for name,h in BOUND.items():
    if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:
        raise ValueError('bound source mismatch: '+name)
sys.path.insert(0,str(ROOT/'R05LC'))
import replay
long=replay.long
kernel=long.r05.c14.F.b.iaaft
BASE=20261204
B=20
def digest(x):
    return hashlib.sha256(np.asarray(x,dtype='<f8').tobytes()).hexdigest()
def check_hash(x,h):
    if long.r05.hash_array(x)!=h:raise ValueError('reconstructed array mismatch')
def amp(x):return abs(np.fft.rfft(x-x.mean()))
def errors(x,y):
    a,b=amp(x),amp(y)
    w=np.full(len(a),2.);w[0]=1.
    if len(x)%2==0:w[-1]=1.
    return float(np.linalg.norm(b-a)/np.linalg.norm(a)),float(np.linalg.norm(np.sqrt(w)*(b-a))/np.linalg.norm(np.sqrt(w)*a))
def accept(x,ys,es):
    hs=[digest(y) for y in ys]
    return bool(ys and len(ys)==len(es) and len(set(hs))==len(hs) and digest(x) not in hs
        and all(np.array_equal(np.sort(x),np.sort(y)) for y in ys)
        and all(np.isfinite(e) and 0<=e<=.02 for e in es))
def run(cache,index):
    plan=json.loads((ROOT/'R05/source-plan.json').read_text())['sources']
    records=json.loads((ROOT/'R05LC/result.json').read_text())['records']
    s=plan[index];rec=records[index];name=s['event']
    if rec['event']!=name or rec['status']!='COMPLETE':raise ValueError('record mismatch')
    receipt=json.loads((ROOT/'R05L/source-receipt.json').read_text())['sources'][0] if index==0 else json.loads((ROOT/'R05LC'/(name+'-receipt.json')).read_text())
    path=cache/(name+'.hdf5')
    if long.analyse(path,s,receipt)!=rec:raise ValueError('prior analysis mismatch')
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=rec['source_sha256']:raise ValueError('source changed')
    with h5py.File(io.BytesIO(data),'r') as h:
        x=h['strain/Strain'][:];start=int(h['meta/GPSstart'][()]);dq=h['quality/simple/DQmask'][:];inj=h['quality/injections/Injmask'][:]
    t=math.floor(s['gps'])
    blocks=[long.extract(x,dq,inj,start,t,*z['span']) for z in rec['training']]
    for v,z in zip(blocks,rec['training'],strict=True):check_hash(v,z['sha256'])
    p=long.psd(blocks);check_hash(p,rec['psd_sha256'])
    rows=[]
    for wi,z in enumerate(rec['rows']):
        o=z['offset'];raw=long.extract(x,dq,inj,start,t,o-4,o+4)
        check_hash(raw,z['input_sha256']);v=long.whiten(raw,p);check_hash(v,z['whitened_sha256'])
        a=amp(v);freq=np.fft.rfftfreq(len(v),1/long.FS)
        bands=[freq<20,(freq>=20)&(freq<=300),freq>300]
        ys=[];es=[];details=[]
        for k in range(B):
            y,e,i=kernel(v,np.random.default_rng(np.random.SeedSequence([BASE,index,wi,k])))
            u,w=errors(v,y)
            if abs(u-e)>1e-14:raise ValueError('kernel error mismatch')
            b=amp(y);ys.append(y);es.append(e)
            details.append(dict(k=k,sha256=digest(y),error=u,weighted_error=w,iterations=i,marginal_equal=bool(np.array_equal(np.sort(v),np.sort(y))),band_errors=[float(np.linalg.norm((b-a)[m])/np.linalg.norm(a[m])) for m in bands]))
        rows.append(dict(offset=o,input_sha256=z['whitened_sha256'],accepted=accept(v,ys,es),surrogates=details))
    return dict(event=name,source_sha256=rec['source_sha256'],rows=rows)
if __name__=='__main__':
    index=int(sys.argv[2]);r=run(Path(sys.argv[1]),index)
    out=HERE/('event-%02d.json'%index)
    out.write_text(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(r['event'],[(v['offset'],v['accepted'],max(z['error'] for z in v['surrogates'])) for v in r['rows']],flush=True)
