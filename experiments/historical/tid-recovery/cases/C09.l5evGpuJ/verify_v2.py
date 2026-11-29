"""Compare immutable v2 attachment with the frozen C06 estimator and receipts."""
import hashlib,json
from pathlib import Path
from unittest.mock import patch
import numpy as np
import response_vector_receipt_v2 as a
import baseline as b, factorial as f, calibration as c
ref=json.load(open('../C06-repeat.fZFCSsBq/alice-cross-reference.json'))
r06=json.load(open('../C06-repeat.fZFCSsBq/result.json'))
expected=[r for r in r06['new'] if r['process']=='cascade_p07']
orig=json.load(open('original.json'))
q=np.arange(-4.5,4.51,.5)
def canon(h):
    return np.array([h[8]-h[10],h[1]-h[-2],f.width(q[8:11],h[8:11]),f.width(q[1:-1],h[1:-1])])
def attachment(h):
    # Call the actual attached metric function, with the already-computed h curve.
    with patch.object(a,'h_of_q',return_value=dict(zip(q,h))):
        m=a.metrics(None,a.CONFIG,'proj','tau','onesided','minmax')
    return np.array([m[k] for k in a.METRIC_KEYS])
def stat(x):
    h=a.h_of_q(x,a.CONFIG,'proj')
    h=np.array([h[v] for v in q])
    return h,canon(h),attachment(h)
def rank(m):
    return (1+(m[:,1:]>=m[:,:1]).sum(axis=1))/40
def err(a,b):
    d=np.abs(np.array(a)-np.array(b))
    return dict(max=float(d.max()),fails=int((d>1e-12).sum()),count=d.size)
H=[];M=[];V=[];ih=hashlib.sha256()
generr=[];matches=0; orig_input_match=[]
for seed in (f.BASE,c.BASE):
    cfg=dict(a.CONFIG,cascade_seed_base=seed)
    for i in range(32):
        x=b.cascade(np.random.default_rng(np.random.SeedSequence([seed,3,i])))
        xa=a.make_cascade(i,cfg)
        generr.append(float(np.max(abs(x-xa))))
        if seed==c.BASE:
            matches+=np.array_equal(x,xa)
            orig_input_match.append(a.xhash(x)==orig['realisations'][i]['input_sha256'])
        series=[x]
        if seed==c.BASE:
            series += [f.shuffle(x,np.random.SeedSequence([seed,100,3,i,k])) for k in range(39)]
        for y in series:
            ih.update(y.astype('<f8').tobytes())
            h,m,v=stat(y)
            H.append(h);M.append(m);V.append(v)
assert ih.hexdigest()==ref['input_sha256']
M=np.array(M);V=np.array(V)
r=np.array(ref['metrics'])
ordered_keys=['narrow_h','wide_h','narrow_alpha','wide_alpha']
p=np.array([[v['p'][k] for k in ordered_keys] for v in expected])
pv=rank(V[32:].reshape(32,40,4));pm=rank(M[32:].reshape(32,40,4))
# Compare the actual CLI's original-input records against authoritative C06 records.
actual_values=np.array([[v[k]['value'] for k in a.METRIC_KEYS] for v in orig['realisations']])
actual_p=np.array([[v[k]['pvalue'] for k in a.METRIC_KEYS] for v in orig['realisations']])
old_arrays=np.array([[v['observed'][k] for k in ordered_keys] for v in expected])
# A simple non-monotone alpha curve makes the stencil defect observable.
h=1+.05*q*q
w=canon(h);v=attachment(h)
assert not np.allclose(w,v,atol=1e-12,rtol=0)
report=dict(case='C09',source_sha256=hashlib.sha256(Path('response_vector_receipt_v2.py').read_bytes()).hexdigest(),
 input_sha256=ih.hexdigest(),series=len(H),matched_h=err(H,ref['h']),matched_canonical_metrics=err(M,r),matched_v2_metrics=err(V,r),
 same_h_stencil_difference=err(V,M),original_cli_observed=err(actual_values,old_arrays),
 original_hash_matches=sum(orig_input_match),same_seed_exact_array_matches=int(matches),generator_max_abs=max(generr),
 original_p_mismatches=int((actual_p!=p).sum()),matched_canonical_p_mismatches=int((pm!=p).sum()),matched_v2_p_mismatches=int((pv!=p).sum()),
 matched_canonical_reject=(pm<=.05).sum(axis=0).tolist(),matched_v2_reject=(pv<=.05).sum(axis=0).tolist(),
 cubic_tau_counterexample=dict(h='1+0.05*q^2',canonical=w.tolist(),v2=v.tolist()),
 metric_order=ordered_keys,inference='NONE')
Path('verification.json').write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n')
print(json.dumps(report,indent=2))
