"""C06 calibration of two estimands and paired Monte Carlo permutation ranks."""
import json
import numpy as np
import factorial as f
import baseline as b
Q=f.Q
KEYS=['narrow_h','narrow_alpha','wide_h','wide_alpha']
BASE=20261130
B=39
def contrasts(h):
    out={}
    for label,bound in [('narrow',.5),('wide',4)]:
        m=abs(Q)<=bound
        out[label+'_h']=float(h[m][0]-h[m][-1])
        out[label+'_alpha']=f.width(Q[m],h[m])
    return out
def estimate(x):
    h=np.polyfit(np.log(b.SCALES),np.log(f.fluct(x,b.SCALES,Q,2)),1)[0]
    return contrasts(h)
def rank_p(obs,perms):
    return (1+sum(v>=obs for v in perms))/(1+len(perms))
def main():
    old=[];new=[]
    for j,(name,make) in enumerate(f.CLASSES):
        for i in range(32):
            oldx=make(np.random.default_rng(np.random.SeedSequence([f.BASE,j,i])))
            old.append(dict(process=name,rep=i,**estimate(oldx)))
            x=make(np.random.default_rng(np.random.SeedSequence([BASE,j,i])))
            a=estimate(x)
            sur=[estimate(f.shuffle(x,np.random.SeedSequence([BASE,100,j,i,k]))) for k in range(B)]
            p={key:rank_p(a[key],[s[key] for s in sur]) for key in KEYS}
            new.append(dict(process=name,rep=i,observed=a,surrogates=sur,p=p))
    with open('result.json','w') as out: json.dump(dict(case='C06',seed=BASE,B=B,old=old,new=new,inference='NONE'),out,sort_keys=True,separators=(',',':'),allow_nan=False)
if __name__=='__main__':main()
