"""Predeclared descriptive event-window comparison, not a search or detection."""
import hashlib
import io
import json
import platform
import sys
from pathlib import Path

import h5py
import numpy as np
import pywt
import scipy
from scipy.signal import butter, sosfiltfilt

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'C14'))
import c14

FS=4096
GPS=1126259446
EVENT=7

def windows():
    return [(k,(1+2*k)*FS,(3+2*k)*FS) for k in range(15) if k not in (6,8)]

def validate_quality(dq):
    if np.shape(dq)!=(32,) or not np.all(dq==127):
        raise ValueError('unexpected DQ mask')

def verify_bytes(data,expected):
    if hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError('source checksum mismatch')

def normalize(x):
    rms=np.sqrt(np.mean(x*x))
    if not np.isfinite(rms) or rms<=0:
        raise ValueError('invalid RMS')
    return x/rms

def load(root,source):
    data=(root/source['repo_relative_path']).read_bytes()
    verify_bytes(data,source['sha256'])
    if len(data)!=source['size'] or hashlib.md5(data).hexdigest()!=source['publisher_md5']:
        raise ValueError('source length or publisher checksum mismatch')
    with h5py.File(io.BytesIO(data),'r') as f:
        d=f['strain/Strain'];x=d[:]
        dq=f['quality/simple/DQmask'][:];inj=f['quality/injections/Injmask'][:]
        det=f['meta/Detector'][()].decode()
        if (f['meta/GPSstart'][()]!=GPS or f['meta/Duration'][()]!=32 or
            d.attrs['Xspacing']!=1/FS or d.attrs['Xstart']!=GPS or
            x.shape!=(32*FS,) or not np.isfinite(x).all() or inj.shape!=(32,)):
            raise ValueError('source metadata mismatch')
        validate_quality(dq)
    if det not in ('H1','L1') or not np.all(inj==(31 if det=='H1' else 23)):
        raise ValueError('unexpected detector/injection mask')
    return det,x,dq,inj

def main():
    root=Path(__file__).resolve().parent.parent
    m=json.loads((root/'source-manifest.json').read_text())
    sources=[x for x in m['sources'] if x['case']=='R01']
    if len(sources)!=2:raise ValueError('need both detectors')
    sos=butter(4,[20,300],btype='bandpass',fs=FS,output='sos')
    rows=[]
    for source in sources:
        det,x,dq,inj=load(root,source)
        for kind,y in [('raw',x),('bandpass',sosfiltfilt(sos,x))]:
            for k,i,j in windows():
                v=y[i:j]
                rows.append(dict(detector=det,kind=kind,k=k,event=k==EVENT,
                    gps_start=GPS+i//FS,gps_end_exclusive=GPS+j//FS,
                    dq=dq[i//FS:j//FS].tolist(),injection=inj[i//FS:j//FS].tolist(),
                    source_sha256=source['sha256'],input_sha256=hashlib.sha256(v.astype('<f8').tobytes()).hexdigest(),
                    rms=float(np.sqrt(np.mean(v*v))),contrast=c14.estimate(normalize(v))))
    if len(rows)!=52 or len({(r['detector'],r['kind'],r['k']) for r in rows})!=52:
        raise ValueError('incomplete comparison')
    summaries=[]
    for det in ('H1','L1'):
        for kind in ('raw','bandpass'):
            z=[r for r in rows if r['detector']==det and r['kind']==kind]
            e=next(r for r in z if r['event'])
            for method,value in e['contrast'].items():
                controls=[r['contrast'][method] for r in z if not r['event']]
                summaries.append(dict(detector=det,kind=kind,method=method,event=value,
                    control_min=min(controls),control_median=float(np.median(controls)),
                    control_max=max(controls),controls_below=sum(v<value for v in controls)))
    gate=all(s['controls_below']==12 for s in summaries if s['kind']=='bandpass' and s['method']=='db2')
    result=dict(case='R04',python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                h5py=h5py.__version__,pywavelets=pywt.__version__,filter_sos=sos.tolist(),
                rows=rows,summaries=summaries,descriptive_gate=gate,inference='NONE')
    Path('result.json').write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
