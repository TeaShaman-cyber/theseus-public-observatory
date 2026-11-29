import hashlib,json,sys
from pathlib import Path
import numpy as np
import cascade_mfdfa_calibration as a
import factorial as f, baseline as b, calibration as c
ref=json.load(open('../C06-repeat.fZFCSsBq/alice-cross-reference.json'))
q=np.arange(-4.5,4.51,.5)
ih=hashlib.sha256(); H=[]; M=[]; ranks=[]; generr=[]
for seed in (f.BASE,c.BASE):
 for i in range(32):
  x=b.cascade(np.random.default_rng(np.random.SeedSequence([seed,3,i])))
  a.CASCADE_SEED_BASE=seed
  generr.append(float(np.max(np.abs(a.make_cascade(i)-x))))
  series=[x]
  if seed==c.BASE:series += [f.shuffle(x,np.random.SeedSequence([seed,100,3,i,k])) for k in range(39)]
  block=[]
  for y in series:
   ih.update(y.astype('<f8').tobytes())
   hh=a.h_of_q(y,q); h=np.array([hh[v] for v in q]); H.append(h)
   m=[h[8]-h[10],h[1]-h[-2],f.width(q[8:11],h[8:11]),f.width(q[1:-1],h[1:-1])]
   M.append(m);block.append(m)
  if len(block)==40:
   z=np.array(block);ranks.append(((1+(z[1:]>=z[0]).sum(axis=0))/40).tolist())
assert ih.hexdigest()==ref['input_sha256']
hh=np.abs(np.array(H)-np.array(ref['h'])); mm=np.abs(np.array(M)-np.array(ref['metrics']))
report=dict(case='C07',python=sys.version.split()[0],numpy=np.__version__,source_sha256=hashlib.sha256(Path('cascade_mfdfa_calibration.py').read_bytes()).hexdigest(),input_sha256=ih.hexdigest(),series=len(H),h_count=hh.size,metric_count=mm.size,max_h_abs_difference=float(hh.max()),max_metric_abs_difference=float(mm.max()),h_above_1e12=int((hh>1e-12).sum()),metric_above_1e12=int((mm>1e-12).sum()),max_generator_abs_difference=max(generr),c05_medians=np.median(M[:32],axis=0).tolist(),c05_reference_medians=np.median(ref['metrics'][:32],axis=0).tolist(),c06_p_le_05=(np.array(ranks)<=.05).sum(axis=0).tolist(),reference_p_le_05=[32,32,32,24],strict_all_values_1e12=bool(hh.max()<=1e-12 and mm.max()<=1e-12),inference='NONE')
Path('crosscheck.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
print(json.dumps(report,indent=2))
