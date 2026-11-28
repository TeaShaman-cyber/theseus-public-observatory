"""Paired diagnostic of finite-difference conventions, not new evidence."""
import json
import numpy as np
import calibration as c
import factorial as f
import baseline as b
Q=np.arange(-4.5,4.51,.5)
def estimate(x):
    h=np.polyfit(np.log(b.SCALES),np.log(f.fluct(x,b.SCALES,Q,2)),1)[0]
    alpha=np.gradient(Q*h-1,Q,edge_order=2)
    out={}
    for label,bound in [('narrow',.5),('wide',4)]:
        m=abs(Q)<=bound
        out[label+'_central']=float(np.ptp(alpha[m]))
        out[label+'_boundary']=f.width(Q[m],h[m])
        out[label+'_h']=float(h[m][0]-h[m][-1])
    return out
def main():
    original=json.load(open('result.json'))
    lookup={(v['process'],v['rep']):v for v in original['new']}
    rows=[]; old=[]
    maxerr=0.; negobs=0; negsur=0
    for j,(name,make) in enumerate(f.CLASSES):
        for i in range(32):
            old.append(dict(process=name,rep=i,**estimate(make(np.random.default_rng(np.random.SeedSequence([f.BASE,j,i]))))))
            x=make(np.random.default_rng(np.random.SeedSequence([c.BASE,j,i])))
            a=estimate(x)
            s=[estimate(f.shuffle(x,np.random.SeedSequence([c.BASE,100,j,i,k]))) for k in range(c.B)]
            v=lookup[name,i]
            for now,before in [(a,v['observed']),*zip(s,v['surrogates'])]:
                for label in ('narrow','wide'):
                    assert abs(now[label+'_boundary']-before[label+'_alpha'])<1e-11
                    assert abs(now[label+'_h']-before[label+'_h'])<1e-11
                maxerr=max(maxerr,abs(now['narrow_boundary']-2*abs(now['narrow_h'])))
            negobs+=a['narrow_h']<0
            negsur+=sum(z['narrow_h']<0 for z in s)
            rows.append(dict(process=name,rep=i,observed=a,surrogates=s,p={k:c.rank_p(a[k],[z[k] for z in s]) for k in a}))
    report=dict(case='C06-boundary-sensitivity',original_case='C06',inference='NONE',q=Q.tolist(),old=old,new=rows,narrow_identity_max_error=maxerr,negative_narrow_h_observed=int(negobs),negative_narrow_h_surrogates=int(negsur))
    with open('boundaries.json','w') as out:json.dump(report,out,sort_keys=True,separators=(',',':'),allow_nan=False)
    print('MAX_IDENTITY_ERROR',maxerr,'NEGATIVE_OBS',negobs,'NEGATIVE_SUR',negsur)
    for name,_ in f.CLASSES:
        a=[v for v in old if v['process']==name]
        z=[v for v in rows if v['process']==name]
        for label in ('narrow','wide'):
            for mode in ('boundary','central'):
                key=label+'_'+mode
                print(name,key,'C05',round(float(np.median([v[key] for v in a])),5),'C06',round(float(np.median([v['observed'][key] for v in z])),5),'reject',sum(v['p'][key]<=.05 for v in z))
if __name__=='__main__':main()
