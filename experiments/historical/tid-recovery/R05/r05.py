"""R05-S short-record feasibility; long-record experiment remains separate."""
import datetime
import hashlib
import itertools
import json
import math
import platform
import sys
from pathlib import Path

import h5py
import numpy as np
import scipy
from scipy.signal import butter,periodogram,sosfiltfilt
from scipy.signal.windows import tukey

ROOT=Path(__file__).resolve().parent.parent
ESTIMATOR_SOURCES=json.loads((ROOT/'R05/estimator-sources.json').read_text())
EXPECTED_ESTIMATORS={'C14/c14.py','C13/c13.py','C12/c12.py','C11/leader_pilot.py',
    'cases/C06.NVaSdXXU/baseline.py','cases/C06.NVaSdXXU/calibration.py','cases/C06.NVaSdXXU/factorial.py'}

def verify_estimator_sources(root,expected):
    if set(expected)!=EXPECTED_ESTIMATORS:
        raise ValueError('estimator source set mismatch')
    for name,digest in expected.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('estimator source checksum mismatch: '+name)

verify_estimator_sources(ROOT,ESTIMATOR_SOURCES)
sys.path.insert(0,str(ROOT/'C14'))
import c14

FS=4096
TRAIN=[(-15,-11),(-6,-2),(2,6),(10,14)]
OFFSETS=(-8,0,8)
Q=np.arange(-5.,5.01,.5)
SCALES=np.unique(np.logspace(1,np.log10(8192//4),10).astype(int))
SOS=butter(4,[20,300],fs=FS,btype='bandpass',output='sos')

def sha(data):return hashlib.sha256(data).hexdigest()

def hash_array(x):return sha(x.astype('<f8').tobytes())

def check_quality(dq,inj):
    if len(dq)==0 or len(dq)!=len(inj) or not np.all((dq&7)==7) or not np.all((inj&3)==3):
        raise ValueError('quality or injection flags fail')

def psd(blocks):
    if len(blocks)!=4 or any(v.shape!=(4*FS,) or not np.isfinite(v).all() for v in blocks):
        raise ValueError('four complete PSD blocks required')
    p=np.mean([periodogram(x,fs=FS,window='hann',detrend='constant')[1] for x in blocks],axis=0)
    if not np.isfinite(p).all() or np.any(p<=0):raise ValueError('nonpositive PSD')
    return p

def whiten(x,p):
    if x.shape!=(4*FS,) or p.shape!=(2*FS+1,) or not np.isfinite(x).all() or not np.all(np.isfinite(p)&(p>0)):
        raise ValueError('invalid whitening inputs')
    y=np.fft.irfft(np.fft.rfft((x-x.mean())*tukey(len(x),.25))/np.sqrt(p)*np.sqrt(2/FS),n=len(x))
    y=sosfiltfilt(SOS,y)[FS:3*FS]
    rms=np.sqrt(np.mean(y*y))
    if not np.isfinite(rms) or rms<=0:raise ValueError('bad RMS')
    return y/rms

def null_counts(n):
    a=[1]
    for _ in range(n):
        b=[0]*(len(a)+2)
        for i,v in enumerate(a):
            for j in range(3):b[i+j]+=v
        a=b
    return a

def read_source(path,size):
    if type(size) is not int or not 0<size<=2_000_000 or path.stat().st_size!=size:
        raise ValueError('source checksum mismatch: size')
    with path.open('rb') as f:data=f.read(size+1)
    if len(data)!=size:raise ValueError('source checksum mismatch: size')
    return data

def unavailable(receipt):
    return dict({k:receipt[k] for k in ('event','url','gps','gps_start','bytes','sha256')},
                status='UNAVAILABLE',reason='source file missing')

def load(path,s,receipt):
    if receipt.get('status')!='COMPLETE':
        raise ValueError('source receipt not complete')
    if (receipt['event']!=s['event'] or receipt['url']!=s['strain']['url']
        or receipt['gps']!=s['gps'] or receipt['gps_start']!=s['strain']['GPSstart']):
        raise ValueError('source receipt identity mismatch')
    data=read_source(path,receipt['bytes'])
    if sha(data)!=receipt['sha256']:
        raise ValueError('source checksum mismatch')
    import io
    with h5py.File(io.BytesIO(data),'r') as f:
        d=f['strain/Strain']; start=int(f['meta/GPSstart'][()])
        dq=f['quality/simple/DQmask'][:];inj=f['quality/injections/Injmask'][:]
        qnames=[x.decode() for x in f['quality/simple/DQShortnames'][:]]
        inames=[x.decode() for x in f['quality/injections/InjShortnames'][:]]
        if (start!=s['strain']['GPSstart'] or f['meta/Duration'][()]!=32 or f['meta/Detector'][()]!=b'L1'
            or d.attrs['Xspacing']!=1/FS or d.attrs['Xstart']!=start or d.shape!=(32*FS,)
            or dq.shape!=(32,) or inj.shape!=(32,) or qnames[:3]!=['DATA','CBC_CAT1','CBC_CAT2']
            or inames[:2]!=['NO_CBC_HW_INJ','NO_BURST_HW_INJ']):
            raise ValueError('source metadata mismatch')
        x=d[:]
    rec=dict(event=s['event'],url=s['strain']['url'],bytes=len(data),sha256=sha(data),
             gps_start=start,gps=s['gps'],dq=dq.tolist(),injection=inj.tolist(),
             dq_names=qnames,injection_names=inames)
    return x,dq,inj,rec

def extract(x,dq,inj,start,t,a,b):
    i=t+a-start;j=t+b-start
    if not 0<=i<j<=32:raise ValueError('outside record')
    check_quality(dq[i:j],inj[i:j])
    v=x[i*FS:j*FS]
    if not np.isfinite(v).all():raise ValueError('nonfinite strain')
    return v

def analyse(path,s,receipt):
    x,dq,inj,rec=load(path,s,receipt)
    t=math.floor(s['gps']);start=rec['gps_start']
    try:
        blocks=[extract(x,dq,inj,start,t,a,b) for a,b in TRAIN]
        p=psd(blocks)
        rows=[]
        for k in OFFSETS:
            raw=extract(x,dq,inj,start,t,k-2,k+2)
            v=whiten(raw,p)
            a=c14.estimate(v)
            h=np.polyfit(np.log(SCALES),np.log(c14.F.fluct(v,SCALES,Q,2)),1)[0]
            a['mfdfa_wide_alpha']=c14.F.width(Q,h)
            a['mfdfa_narrow_alpha']=2*abs(a['mfdfa'])
            rows.append(dict(offset=k,gps_start=t+k-1,gps_end=t+k+1,input_sha256=hash_array(raw),
                             whitened_sha256=hash_array(v),contrast=a))
        ranks={name:sum(r['contrast'][name]<rows[1]['contrast'][name] for r in (rows[0],rows[2])) for name in rows[1]['contrast']}
        rec.update(status='COMPLETE',psd_sha256=hash_array(p),training_sha256=[hash_array(v) for v in blocks],rows=rows,ranks=ranks)
    except ValueError as exc:rec.update(status='EXCLUDED',reason=str(exc))
    return rec

def main():
    sources=json.loads(Path('source-plan-short.json').read_text())['sources']
    receipts=json.loads(Path('source-receipt.json').read_text())['sources']
    by_event={r['event']:r for r in receipts}
    if len(by_event)!=len(receipts) or len(sources)!=len(receipts) or set(by_event)!={s['event'] for s in sources}:
        raise ValueError('source receipt set mismatch')
    rows=[]
    for s in sources:
        path=Path(sys.argv[1])/(s['event']+'-short.hdf5')
        if not path.is_file():rows.append(unavailable(by_event[s['event']]));continue
        rows.append(analyse(path,s,by_event[s['event']]))
    accepted=[r for r in rows if r['status']=='COMPLETE']
    counts=null_counts(10)
    sums={k:sum(r['ranks'][k] for r in accepted) for k in accepted[0]['ranks']} if accepted else {}
    out=dict(case='R05-S',python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,h5py=h5py.__version__,
             records=rows,complete=len(accepted),rank_sums=sums,null_counts=counts,critical=17,
             gate=(sums['db2']>=17 if len(accepted)==10 else None),inference='NONE')
    Path('result.json').write_text(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
