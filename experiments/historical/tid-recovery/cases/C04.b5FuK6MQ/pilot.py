"""C04 disposable scientific method pilot. Not an accepted production estimator."""
import json
import math
import platform
from pathlib import Path
import numpy as np

N=8192
Q=np.arange(-4.,5.)
SCALES=[16,24,32,48,64,96,128,192,256,384,512]
BASE=20261128

def spectral_energy(x):
    x=np.asarray(x,dtype=float)
    f=abs(np.fft.rfft(x))**2
    f[1:]*=2
    if len(x)%2==0: f[-1]/=2
    return float(f.sum()/len(x))

def fluctuations(x,scales,q):
    x=np.asarray(x,dtype=float)
    if x.ndim!=1 or not np.isfinite(x).all() or np.ptp(x)==0:
        raise ValueError("complete nonconstant series required")
    y=np.cumsum(x-x.mean())
    rows=[]
    for s in scales:
        k=len(x)//s
        if s<4 or k<2: raise ValueError("insufficient segment support")
        b=np.concatenate([y[:k*s].reshape(k,s),y[-k*s:].reshape(k,s)],axis=0)
        t=np.linspace(-1,1,s)
        basis=np.linalg.qr(np.column_stack([np.ones(s),t,t*t]))[0]
        v=np.mean((b-(b@basis)@basis.T)**2,axis=1)
        if np.any(v<=0) or not np.isfinite(v).all():
            raise ValueError("nonpositive segment variance")
        logv=np.log(v)
        rows.append([np.exp(logv.mean()/2) if z==0 else np.exp(np.logaddexp.reduce(z*logv/2)/z-np.log(len(v))/z) for z in q])
    return np.asarray(rows)

def metrics(x):
    f=fluctuations(x,SCALES,Q)
    log_s=np.log(SCALES)
    log_f=np.log(f)
    h=np.polyfit(log_s,log_f,1)[0]
    tau=Q*h-1
    alpha=np.gradient(tau,Q,edge_order=2)
    fitted=np.polyval(np.polyfit(log_s,log_f[:,6],1),log_s)
    r2=1-np.sum((log_f[:,6]-fitted)**2)/np.sum((log_f[:,6]-log_f[:,6].mean())**2)
    return {"width":float(np.ptp(alpha)), "h2":float(h[6]),"q2_r2":float(r2)}

def iaaft(x,rng):
    x=np.asarray(x,dtype=float)
    target=np.sort(x)
    amplitude=abs(np.fft.rfft(x-x.mean()))
    denom=np.linalg.norm(amplitude)
    if denom==0: raise ValueError("constant target")
    y=rng.permutation(x)
    best=y.copy()
    error=float(np.linalg.norm(abs(np.fft.rfft(y-y.mean()))-amplitude)/denom)
    for i in range(1,151):
        f=np.fft.rfft(y-y.mean())
        z=np.fft.irfft(amplitude*np.exp(1j*np.angle(f)),n=len(x))
        new=np.empty_like(y)
        new[np.argsort(z,kind="stable")]=target
        err=float(np.linalg.norm(abs(np.fft.rfft(new-new.mean()))-amplitude)/denom)
        if err<error: best,error=new.copy(),err
        if np.array_equal(new,y): break
        y=new
    return best,error,i

def entropy(*xs):
    a=np.column_stack(xs)
    _,counts=np.unique(a,axis=0,return_counts=True)
    probs=counts/counts.sum()
    return float(-np.sum(probs*np.log2(probs)))

def mi(x,y):
    return entropy(x)+entropy(y)-entropy(x,y)

def cmi(x,y,z):
    return entropy(x,z)+entropy(y,z)-entropy(z)-entropy(x,y,z)

def arfima(rng):
    # Finite truncation and burn-in; not exact stationary infinite-memory draw.
    coeff=np.ones(N)
    for i in range(1,N): coeff[i]=coeff[i-1]*(i-1+.3)/i
    z=rng.normal(size=2*N)
    conv=np.fft.irfft(np.fft.rfft(z,n=4*N)*np.fft.rfft(coeff,n=4*N),n=4*N)
    return conv[N:2*N]

def cascade(rng):
    mass=np.ones(1)
    for _ in range(13):
        left=np.where(rng.integers(0,2,len(mass))==0,.7,.3)
        mass=np.column_stack([mass*left,mass*(1-left)]).ravel()
    return mass*N

def interpolate(x):
    x=np.asarray(x,dtype=float)
    ok=np.isfinite(x)
    if not ok[0] or not ok[-1]: raise ValueError("no endpoint extrapolation")
    t=np.arange(len(x))
    return np.interp(t,t[ok],x[ok])

def smooth(x,w):
    k=w//2
    return np.convolve(np.pad(x,k,mode="reflect"),np.ones(w)/w,mode="valid")

def main():
    classes={"white":lambda r:r.normal(size=N),"student_t3":lambda r:r.standard_t(3,size=N),"arfima_truncated_d03":arfima,"cascade_p07":cascade}
    report={"schema_version":1,"case":"C04","inference":"NONE","python":platform.python_version(),"numpy":np.__version__,"seed":BASE,"n":N,"q":Q.tolist(),"scales":SCALES,"classes":{}}
    for j,(name,make) in enumerate(classes.items()):
        samples=[]
        for i in range(16):
            x=make(np.random.default_rng(np.random.SeedSequence([BASE,j,i])))
            samples.append(metrics(x))
            if i==0: first=x.copy()
        sur=[]
        for k in range(19):
            s,e,it=iaaft(first,np.random.default_rng(np.random.SeedSequence([BASE,100,j,k])))
            assert np.array_equal(np.sort(first),np.sort(s))
            sur.append({"error":e,"iterations":it,"accepted":e<=.02,**metrics(s)})
        report["classes"][name]={"replicates":samples,"surrogates":sur}
    t=np.arange(N)
    truth=np.sin(2*np.pi*t/241)+.5*np.sin(2*np.pi*t/37)+2*np.exp(-((t-4000)/14)**2)
    rng=np.random.default_rng(np.random.SeedSequence([BASE,200]))
    noisy=truth+.6*rng.normal(size=N)
    mask=rng.random(N)<.10
    mask[500:540]=True;mask[4000:4020]=True;mask[[0,-1]]=False
    observed=noisy.copy();observed[mask]=np.nan
    filled=interpolate(observed)
    truth_m=metrics(truth)
    rec={}
    for name,x in [("linear",filled)]+[(f"mean_{w}",smooth(filled,w)) for w in (5,21,61)]:
        m=metrics(x)
        rec[name]={**m,"rmse":float(np.sqrt(np.mean((x-truth)**2))),"gap_rmse":float(np.sqrt(np.mean((x[mask]-truth[mask])**2))),"width_abs_error":abs(m["width"]-truth_m["width"])}
    report["reconstruction"]={"truth":truth_m,"missing":int(mask.sum()),"methods":rec}
    a=np.array([0,0,1,1]);b=np.array([0,1,0,1])
    report["entropy_controls"]={"duplicate_mi_bits":mi(a,a),"independent_mi_bits":mi(a,b),"xor_marginal_mi_bits":mi(a,a^b),"xor_conditional_mi_bits":cmi(a,a^b,b)}
    Path("result.json").write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":main()
