"""Predeclared P1-P4 operationalizations and full median curves."""
import json
from pathlib import Path
import numpy as np

def summary(r):
    out={}
    rhos=(0,4,8,12,16,24,32)
    for sign in (1,-1):
        z={}
        for k in ('db2','db3','mfdfa','wide','wide_cut'):
            a={rho:[v['metrics'][k] for v in r['rows'] if v['sign']==sign and v['rho']==rho] for rho in rhos}
            if any(len(v)!=32 for v in a.values()):raise ValueError('coverage')
            h={rho:np.array([v['h'] for v in a[rho]]) for rho in rhos}
            z[k]=[dict(rho=rho,h_median=np.median(h[rho],axis=0).tolist(),
                h_paired_delta_median=np.median(h[rho]-h[0],axis=0).tolist(),
                **{m+'_median':float(np.median([v[m] for v in a[rho]])) for m in a[rho][0] if m!='h'},
                **{m+'_paired_delta_median':float(np.median([v[m]-b[m] for v,b in zip(a[rho],a[0],strict=True)])) for m in ('width','width_q1')})
                for rho in rhos]
        plus=np.array([v['h_paired_delta_median'][11] for v in z['db2']])
        minus=z['db2'][-1]['h_paired_delta_median'][9]
        dw=np.array([v['Dwide_median'] for v in z['wide']]);d=np.array([v['D_median'] for v in z['db2']])
        wide=z['wide'][-1]['width_paired_delta_median']
        q1=z['wide'][-1]['width_q1_paired_delta_median']
        cut=z['wide_cut'][-1]['width_paired_delta_median']
        z['screens']=dict(P1_plus_nondecreasing=bool(np.all(np.diff(plus)>=-1e-12)),
            P1_minus_flat=bool(abs(minus)<=.25*abs(plus[-1])),
            P2_wide_signed_nonincreasing=bool(np.all(np.diff(dw)<=1e-12)),
            P2_same_sign_rho12plus=bool(np.all(np.sign(dw[3:])==np.sign(d[3:]))),
            P3_wide_central_median_slope_flip_16_to32=bool(z['wide'][4]['D_median']*z['wide'][-1]['D_median']<0),
            P3_db2_central_median_slope_flip_16_to32=bool(d[4]*d[-1]<0),
            P4_q1_suppression=bool(abs(q1)<=.25*abs(wide)),
            P4_cut_scale_suppression=bool(abs(cut)<=.25*abs(wide)))
        out[str(sign)]=z
    return out
if __name__=='__main__':
    r=json.loads(Path('result.json').read_text())
    Path('summary.json').write_text(json.dumps(summary(r),sort_keys=True,indent=2,allow_nan=False)+'\n')
