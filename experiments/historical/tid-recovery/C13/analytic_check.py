"""Check the exact dyadic binomial-cascade contrast, without leader suprema."""
import json
import math
import numpy as np
import c13

def theoretical():
    return 2*math.log2(.5+5/(2*math.sqrt(21)))

def observed(x):
    a=np.asarray(x,dtype=float)
    scales=[]
    moments=[]
    for j in range(1,len(a).bit_length()):
        d=abs(a[::2]-a[1::2])/2
        a=(a[::2]+a[1::2])/2
        s=2**j
        if s in c13.prev.SCALES:
            scales.append(s)
            moments.append([np.log(np.mean(d**q))/q for q in (-.5,.5)])
    h=np.polyfit(np.log(scales),np.array(moments),1)[0]
    return float(h[0]-h[1])

def main():
    target=theoretical()
    rows=[]
    for base in c13.BASES:
        for rep in range(32):
            x=c13.prev.old.f.CLASSES[3][1](np.random.default_rng(np.random.SeedSequence([base,3,rep])))
            value=observed(x)
            rows.append(dict(base=base,rep=rep,contrast=value,error=abs(value-target)))
    maxerr=max(r['error'] for r in rows)
    if maxerr>1e-12:
        raise ValueError(f'analytic reference mismatch: {maxerr}')
    print(json.dumps(dict(target=target,rows=rows,max_abs_error=maxerr),sort_keys=True,indent=2,allow_nan=False))
if __name__=='__main__':main()
