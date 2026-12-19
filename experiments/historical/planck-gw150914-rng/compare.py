import numpy as np
from scipy.signal.windows import tukey
import _core
from pathlib import Path
N=512
def split(x): return sum(((x>>k)&1)<<(2*k) for k in range(11))
hdr=Path('hdr').read_bytes()
assert [j for j in range(0,len(hdr),80) if hdr[j:j+8]==b'END     ']==[560,8240]
cards={hdr[j:j+8].decode().strip():hdr[j+10:j+30].decode().strip(" '") for j in range(2880,8240,80)}
for key,val in {'NSIDE':'2048','ORDERING':'NESTED','TTYPE1':'I_STOKES','TTYPE4':'TMASK','TTYPE6':'I_STOKES_INP','NAXIS1':'40','NAXIS2':'50331648','COORDSYS':'GALACTIC'}.items():assert cards[key]==val
for i in [1,4,6]:assert cards['TFORM'+str(i)]=='1E'
labels=[]; rings=[]; masks=[]
for north in (True,False):
    for r in (256,384,512):
        i=np.arange(r)
        x,y=(2048-r+i,2047-i) if north else (i,r-1-i)
        idx=split(x)+2*split(y)
        lo=2048**2-512**2 if north else 0
        assert np.all((idx>=lo)&(idx<lo+512**2))
        faces=np.arange(4)+(0 if north else 8)
        pix=np.concatenate([f*2048**2+idx for f in faces])
        lon,lat=_core.healpix_nested_to_lonlat(pix,np.intc(2048),.5,.5)
        assert np.max(abs(lon-(np.arange(4*r)+.5)*2*np.pi/(4*r)))<1e-10
        assert np.max(abs(np.sin(lat)-(1-r**2/(3*2048**2))*(1 if north else -1)))<1e-10
        v=np.vstack([np.memmap(f'p{f}',dtype='>f4',mode='r',shape=(512**2,10))[idx-lo] for f in faces]).astype(float)
        assert np.isfinite(v[:,[0,3,5]]).all() and abs(v[:,[0,5]]).max()<.01
        label=('N' if north else 'S')+str(r)
        print(label, len(v),round(np.degrees(lat[0]),6),'mask pass',sum(v[:,3]>=.5),'changed',sum(v[:,0]!=v[:,5]))
        masks.append(v[:,3]>=.5)
        labels.append(label)
        # Native pixels centered half a cell east of zero. Evaluate on integer longitudes.
        m=np.arange(N//2+1)
        z=np.fft.rfft(v[:,[5,0]].T,axis=-1)[:,:len(m)]*N/len(v)
        z*=np.exp(-1j*np.pi*m/len(v))
        z[:,(m<2)|(m>120)]=0
        rings.append(z)
sky=np.stack(rings,axis=1)
t,h=np.loadtxt('gw.txt').T
assert np.max(abs(np.diff(t)-1/4096))<1e-10
templates=[]; keys=[]
for w in (64,128,256):
    u=np.interp(np.linspace(-.2,.025,w),t,h)*tukey(w,.1)
    u=(u-u.mean())/np.linalg.norm(u-u.mean())
    for name,y in [('forward',u),('reverse',u[::-1])]:
        templates.append(np.pad(y,(0,N-w)))
        keys.append((w,name))
T=np.array(templates)
K=np.fft.rfft(T).conj()
def corr(z):
    return np.fft.irfft(z[...,None,:]*K,axis=-1)
def statistic(z):
    c=corr(z)
    return abs(c)/np.sqrt((c*c).mean(axis=-1,keepdims=True))
import hashlib
ref=Path('reference').read_text()
for f in ['gw.txt','hdr']+[f'p{j}' for j in (0,1,2,3,8,9,10,11)]:
    assert hashlib.sha256(Path(f).read_bytes()).hexdigest() in ref
print('10 inputs verified')
z=sky[0]
v=statistic(z).max()
print('obs',v)
def test(name,u):
    assert u.shape==(1999,119) and np.all((u>=0)&(u<1)) and len(np.unique(u,axis=0))==len(u)
    out=[]
    for j in range(0,len(u),20):
        phase=np.exp(2j*np.pi*u[j:j+20,None,:])
        a=np.broadcast_to(z,(len(phase),)+z.shape).copy()
        a[:,:,2:121]*=phase
        assert np.allclose(a[:,0]*a[:,1].conj(),z[0]*z[1].conj(),rtol=1e-12,atol=1e-23)
        out.extend(statistic(a).max(axis=(1,2,3)))
    n=int(np.sum(out>=v))
    print(name,n,(n+1)/2000,np.quantile(out,[.5,.95]),flush=True)
    return n
for cls,seed in [(np.random.PCG64,20261219),(np.random.PCG64,20261220),(np.random.Philox,20261219),(np.random.MT19937,20261219)]:
    u=np.random.Generator(cls(seed)).random((1999,257))[:,2:121]
    hits=test(cls.__name__+'-'+str(seed),u)
    if cls is np.random.PCG64 and seed==20261219:
        assert hits==797
        test('PCG64-32bit', (np.floor(u*2**32)+.5)/2**32)
b=Path('sample.bin').read_bytes()
assert hashlib.sha256(b).hexdigest()=='4f6ad2c8f10b74065c7a0b39637405d5edeac1ca1e46c5a2099319a88a03bd73'
u=(np.frombuffer(b,dtype='>u4').reshape(1999,119).astype(float)+.5)/2**32
test('LfD',u)
