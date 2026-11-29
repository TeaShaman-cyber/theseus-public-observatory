"""Exploratory follow-up of C04, not independent validation."""
import json
from statistics import NormalDist
import numpy as np
import pilot as p
q=np.arange(-4,4.001,.5)
classes=[("white",lambda r:r.normal(size=p.N)),("student_t3",lambda r:r.standard_t(3,size=p.N)),("arfima_truncated_d03",p.arfima),("cascade_p07",p.cascade)]
bounds=[.5,1,2,3,4]
gauss=np.array([NormalDist().inv_cdf((i+.5)/p.N) for i in range(p.N)])
results={}
for j,(name,make) in enumerate(classes):
    rows=[]
    for i in range(16):
        x=make(np.random.default_rng(np.random.SeedSequence([p.BASE,j,i])))
        # Average ranks for ties, rather than breaking ties by time index.
        _,inv,counts=np.unique(x,return_inverse=True,return_counts=True)
        midpoint=np.cumsum(counts)-counts/2
        z=np.array([NormalDist().inv_cdf(v/p.N) for v in midpoint])[inv]
        assert np.all(np.diff(z[np.argsort(x)])>=0)
        row={}
        for label,y in [('raw',x),('rank_normal',z)]:
            f=p.fluctuations(y,p.SCALES,q)
            h=np.polyfit(np.log(p.SCALES),np.log(f),1)[0]
            out={}
            for b in bounds:
                m=abs(q)<=b
                alpha=np.gradient(q[m]*h[m]-1,q[m],edge_order=2)
                out[str(b)]=float(np.ptp(alpha))
            row[label]=out
        rows.append(row)
    results[name]=rows
    print(name, {label:[round(float(np.median([r[label][str(b)] for r in rows])),4) for b in bounds] for label in ('raw','rank_normal')})
old=json.load(open("result.json"))
truth=old['reconstruction']['truth']['width']
bias={k:v['width']-truth for k,v in old['reconstruction']['methods'].items()}
print('SIGNED_BIAS',bias)
print('IAAFT', {k:{'accepted':sum(s['accepted'] for s in v['surrogates']),'nonconverged':sum(not s['accepted'] for s in v['surrogates'])} for k,v in old['classes'].items()})
with open('critique_q.json','w') as f: json.dump(dict(inference='NONE',design='exploratory paired same seeds; symmetric q ranges, step .5; average ranks for ties',q_bounds=bounds,results=results,signed_width_bias=bias),f,sort_keys=True,indent=2,allow_nan=False)
