"""R05-L: fixed long-record feasibility; no inference from incomplete cohort."""
import hashlib
import json
import math
import platform
import sys
from pathlib import Path
import h5py
import numpy as np
import scipy
from scipy.signal import periodogram,sosfiltfilt
from scipy.signal.windows import tukey
ROOT=Path(__file__).resolve().parent.parent
BOUND=json.loads((ROOT/'R05L/analysis-sources.json').read_text())
if set(BOUND)!={'R05/r05.py','R05/source-plan.json','R05/estimator-sources.json'}:
    raise ValueError('analysis source set mismatch')
for name,digest in BOUND.items():
    if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
        raise ValueError('analysis source checksum mismatch: '+name)
sys.path.insert(0,str(ROOT/'R05'))
import r05

FS=r05.FS
TRAIN=[(a,a+4) for a in range(-1024,-512,4)]
OFFSETS=(-64,0,64)

def extract(x,dq,inj,start,t,a,b):
    i=t+a-start;j=t+b-start
    if not 0<=i<j<=4096:raise ValueError('outside record')
    r05.check_quality(dq[i:j],inj[i:j])
    v=x[i*FS:j*FS]
    if not np.isfinite(v).all():raise ValueError('nonfinite strain')
    return v

def psd(blocks):
    if len(blocks)<64 or any(v.shape!=(4*FS,) or not np.isfinite(v).all() for v in blocks):
        raise ValueError('at least 64 valid PSD blocks required')
    p=np.mean([periodogram(x,fs=FS,window='hann',detrend='constant')[1] for x in blocks],axis=0)
    if not np.all(np.isfinite(p)&(p>0)):raise ValueError('invalid PSD')
    return p

def whiten(x,p):
    if x.shape!=(8*FS,) or p.shape!=(2*FS+1,) or not np.isfinite(x).all() or not np.all(np.isfinite(p)&(p>0)):
        raise ValueError('invalid whitening inputs')
    p8=np.interp(np.fft.rfftfreq(len(x),1/FS),np.fft.rfftfreq(4*FS,1/FS),p)
    y=np.fft.irfft(np.fft.rfft((x-x.mean())*tukey(len(x),.25))/np.sqrt(p8)*np.sqrt(2/FS),n=len(x))
    y=sosfiltfilt(r05.SOS,y)[3*FS:5*FS]
    rms=np.sqrt(np.mean(y*y))
    if not np.isfinite(rms) or rms<=0:raise ValueError('bad RMS')
    return y/rms

def analyse(path,s,receipt):
    if receipt.get('status')!='COMPLETE':raise ValueError('source receipt not complete')
    data=path.read_bytes()
    if (receipt['event']!=s['event'] or receipt['url']!=s['strain']['url']
        or receipt['gps']!=s['gps'] or receipt['gps_start']!=s['strain']['GPSstart']
        or len(data)!=receipt['bytes'] or hashlib.sha256(data).hexdigest()!=receipt['sha256']):
        raise ValueError('source receipt mismatch')
    import io
    with h5py.File(io.BytesIO(data),'r') as f:
        d=f['strain/Strain'];start=int(f['meta/GPSstart'][()])
        dq=f['quality/simple/DQmask'][:];inj=f['quality/injections/Injmask'][:]
        qnames=[v.decode() for v in f['quality/simple/DQShortnames'][:]]
        inames=[v.decode() for v in f['quality/injections/InjShortnames'][:]]
        if (start!=s['strain']['GPSstart'] or f['meta/Duration'][()]!=4096 or f['meta/Detector'][()]!=b'L1'
            or d.attrs['Xspacing']!=1/FS or d.attrs['Xstart']!=start or d.shape!=(4096*FS,)
            or dq.shape!=(4096,) or inj.shape!=(4096,) or qnames[:3]!=['DATA','CBC_CAT1','CBC_CAT2']
            or inames[:2]!=['NO_CBC_HW_INJ','NO_BURST_HW_INJ']):
            raise ValueError('metadata mismatch')
        x=d[:]
    t=math.floor(s['gps']);rec=dict(event=s['event'],source_sha256=receipt['sha256'],gps_start=start,gps=s['gps'])
    blocks=[];accepted=[];excluded=[]
    for a,b in TRAIN:
        try: v=extract(x,dq,inj,start,t,a,b)
        except ValueError as e:excluded.append(dict(span=[a,b],reason=str(e)));continue
        blocks.append(v);accepted.append(dict(span=[a,b],sha256=r05.hash_array(v)))
    rec.update(training=accepted,excluded_training=excluded)
    try:
        p=psd(blocks);rows=[]
        for o in OFFSETS:
            raw=extract(x,dq,inj,start,t,o-4,o+4);v=whiten(raw,p)
            a=r05.c14.estimate(v)
            h=np.polyfit(np.log(r05.SCALES),np.log(r05.c14.F.fluct(v,r05.SCALES,r05.Q,2)),1)[0]
            a['mfdfa_wide_alpha']=r05.c14.F.width(r05.Q,h)
            a['mfdfa_narrow_alpha']=2*abs(a['mfdfa'])
            i=t+o-4-start;j=t+o+4-start
            rows.append(dict(offset=o,gps_start=t+o-1,gps_end=t+o+1,dq=dq[i:j].tolist(),injection=inj[i:j].tolist(),
                             input_sha256=r05.hash_array(raw),whitened_sha256=r05.hash_array(v),contrast=a))
        ranks={k:sum(rows[i]['contrast'][k]<rows[1]['contrast'][k] for i in (0,2)) for k in rows[1]['contrast']}
        rec.update(status='COMPLETE',psd_sha256=r05.hash_array(p),rows=rows,ranks=ranks)
    except ValueError as e:rec.update(status='EXCLUDED',reason=str(e))
    return rec

def availability(path,receipt):
    if receipt is None:return 'MISSING_RECEIPT' if path.is_file() else 'MISSING_RECEIPT_AND_FILE'
    if receipt.get('status')!='COMPLETE':return 'RECEIPT_NOT_COMPLETE'
    if not path.is_file():return 'MISSING_FILE'
    return 'READY'

def main():
    plan=json.loads(Path('../R05/source-plan.json').read_text())['sources']
    receipts=json.loads(Path('source-receipt.json').read_text())['sources']
    by={r['event']:r for r in receipts}
    if len(by)!=len(receipts) or not set(by)<={s['event'] for s in plan}:raise ValueError('receipt set mismatch')
    rows=[]
    for s in plan:
        name=s['event'];path=Path(sys.argv[1])/(name+'.hdf5')
        status=availability(path,by.get(name))
        if status!='READY':rows.append(dict(event=name,status=status));continue
        rows.append(analyse(path,s,by[name]))
    complete=[r for r in rows if r['status']=='COMPLETE']
    sums={k:sum(r['ranks'][k] for r in complete) for k in complete[0]['ranks']} if len(complete)==10 else None
    out=dict(case='R05-L',records=rows,complete=len(complete),rank_sums=sums,
             gate=(sums['db2']>=17 if sums is not None else None),inference='NONE',
             python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,h5py=h5py.__version__)
    Path('result.json').write_text(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
