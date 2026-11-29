import hashlib,json
from pathlib import Path
import numpy as np
import baseline as b, factorial as f, calibration as c
import response_vector_receipt as a
q=np.arange(-4.5,4.51,.5)
ref=json.load(open('../C06-repeat.fZFCSsBq/alice-cross-reference.json'))
original=json.load(open('../C06-repeat.fZFCSsBq/result.json'))
prior=[v for v in original['new'] if v['process']=='cascade_p07']
def contrasts(h):
 return np.array([h[8]-h[10],h[1]-h[-2],f.width(q[8:11],h[8:11]),f.width(q[1:-1],h[1:-1])])
def projected(x):
 # Isolate projection vs coefficient reconstruction: preserve Alice's scalar power means and per-q OLS.
 y=np.cumsum(x-x.mean()); logs=[]
 for s in b.SCALES:
  k=len(y)//s
  z=np.concatenate([y[:k*s].reshape(k,s),y[-k*s:].reshape(k,s)])
  Q=np.linalg.qr(np.vander(np.linspace(-1,1,s),3,increasing=True))[0]
  v=np.mean((z-(z@Q)@Q.T)**2,axis=1)
  logs.append([.5*np.log(v).mean() if j==0 else np.log((v**(j/2)).mean()**(1/j)) for j in q])
 return np.array([np.polyfit(np.log(b.SCALES),v,1)[0] for v in np.array(logs).T])
H={k:[] for k in ('normal','qr','projection')}; M={k:[] for k in H}; ih=hashlib.sha256()
for seed in (f.BASE,c.BASE):
 for i in range(32):
  x=b.cascade(np.random.default_rng(np.random.SeedSequence([seed,3,i])))
  ys=[x]
  if seed==c.BASE:ys += [f.shuffle(x,np.random.SeedSequence([seed,100,3,i,k])) for k in range(39)]
  for y in ys:
   ih.update(y.astype('<f8').tobytes())
   for k in H:
    if k=='projection':h=projected(y)
    else:
     hh=a.h_of_q(y,a.CONFIG,k);h=np.array([hh[v] for v in q])
    H[k].append(h);M[k].append(contrasts(h))
assert ih.hexdigest()==ref['input_sha256']
report=dict(input_sha256=ih.hexdigest(),series=len(H['qr']),convention='C06 tau gradient edge_order2; range minmax; signed h',tolerance=1e-12,variants={})
for k in H:
 h=np.array(H[k]);m=np.array(M[k]);hd=abs(h-np.array(ref['h']));md=abs(m-np.array(ref['metrics']))
 z=m[32:].reshape(32,40,4);p=(1+(z[:,1:]>=z[:,:1]).sum(axis=1))/40
 expected=np.array([[v['p'][key] for key in c.KEYS] for v in prior])
 report['variants'][k]=dict(max_h=float(hd.max()),h_fail=int((hd>1e-12).sum()),max_metric=float(md.max()),metric_fail=int((md>1e-12).sum()),max_by_metric=md.max(axis=0).tolist(),p_mismatches=int((p!=expected).sum()),rejections=(p<=.05).sum(axis=0).tolist(),median_error=abs(np.median(m[:32],axis=0)-np.median(ref['metrics'][:32],axis=0)).tolist())
Path('comparison.json').write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n')
print(json.dumps(report,indent=2))
# Direct proof of ignored flag at unchanged source.
x=a.make_cascade(0)
assert a.metrics(x,a.CONFIG,'qr','tau','central','minmax')==a.metrics(x,a.CONFIG,'qr','tau','onesided','minmax')
