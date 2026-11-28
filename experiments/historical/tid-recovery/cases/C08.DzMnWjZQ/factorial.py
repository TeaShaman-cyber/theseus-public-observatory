"""C05 paired synthetic sensitivity pilot; no real data or hypothesis acceptance."""
import json
import numpy as np
import baseline as b
BASE=20261129
Q=np.arange(-4.,4.01,.5)
NS=(512,2048,8192)
CLASSES=[("white",lambda r:r.normal(size=b.N)),("student_t3",lambda r:r.standard_t(3,size=b.N)),("arfima_d03",b.arfima),("cascade_p07",b.cascade)]
def shuffle(x,seed):
    y=np.random.default_rng(seed).permutation(x)
    assert np.array_equal(np.sort(x),np.sort(y))
    return y
def fluct(x,scales,q,p):
    y=np.cumsum(x-x.mean())
    rows=[]
    for s in scales:
        k=len(x)//s
        blocks=np.concatenate([y[:k*s].reshape(k,s),y[-k*s:].reshape(k,s)])
        t=np.linspace(-1,1,s)
        a=np.linalg.qr(np.vander(t,p+1,increasing=True))[0]
        v=np.mean((blocks-(blocks@a)@a.T)**2,axis=1)
        if not np.all(np.isfinite(v)&(v>0)):raise ValueError("nonpositive or invalid variance")
        logv=np.log(v)
        rows.append([np.exp(logv.mean()/2) if z==0 else np.exp((np.logaddexp.reduce(z*logv/2)-np.log(len(v)))/z) for z in q])
    return np.array(rows)
def width(q,h):
    if len(q)<3:raise ValueError("need at least 3 q nodes")
    return float(np.ptp(np.gradient(q*h-1,q,edge_order=2)))
def analyse(x,scales,p):
    l=np.log(fluct(x,scales,Q,p)); t=np.log(scales)
    c=np.polyfit(t,l,1); pred=t[:,None]*c[0]+c[1]
    r2=1-np.sum((l-pred)**2,axis=0)/np.sum((l-l.mean(axis=0))**2,axis=0)
    out={}
    for lo in (-4,-2,-.5):
        for hi in (.5,2,4):
            for step in (.5,1.):
                if step==1 and (lo%1 or hi%1):continue
                m=(Q>=lo)&(Q<=hi)&(np.mod(Q,step)==0)
                out[f"{lo}:{hi}:{step}"]=[width(Q[m],c[0,m]),float(r2[m].min())]
    return out
def main():
    rows=[]; moments=[]
    for j,(name,make) in enumerate(CLASSES):
        for i in range(32):
            full=make(np.random.default_rng(np.random.SeedSequence([BASE,j,i])))
            for n in NS:
                x=full[:n]
                y=shuffle(x,np.random.SeedSequence([BASE,100,j,i,n]))
                if name=='student_t3':moments.append([i,n,*[float(np.mean(abs(x)**q)) for q in (1,2,3,4)]])
                grids={'common':[16,24,32,48,64],'adaptive':[s for s in b.SCALES if s<=min(512,n//8)]}
                for p in (1,2,3):
                    for grid,scales in grids.items():
                        a=analyse(x,scales,p);c=analyse(y,scales,p)
                        rows.append(dict(process=name,rep=i,n=n,p=p,grid=grid,raw=a,shuffle=c))
    with open('result.json','w') as f:json.dump(dict(schema=1,seed=BASE,rows=rows,t3_moments=moments,inference='NONE'),f,sort_keys=True,separators=(',',':'),allow_nan=False)
if __name__=='__main__':main()
