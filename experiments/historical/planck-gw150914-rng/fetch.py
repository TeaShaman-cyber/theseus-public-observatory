from pathlib import Path
import subprocess,hashlib,concurrent.futures
p="https://irsa.ipac.caltech.edu/data/Planck/release_3/all-sky-maps/maps/component-maps/cmb/COM_CMB_IQU-smica_2048_R3.00_full.fits"
g="https://gwosc.org/s/events/GW150914/GW150914_4_NR_waveform.txt"
def read(item):
    key,lo,n=item
    out=Path(key)
    cmd=['curl','-fsSL','--max-time','55','--retry','2','--max-filesize',str(n)]
    if lo is not None:
        cmd+=['--range',f'{lo}-{lo+n-1}','-D',key+'.head',p]
    else:cmd+=[g]
    subprocess.run(cmd+['-o',key],check=True)
    if lo is not None:
        assert f'content-range: bytes {lo}-{lo+n-1}/2013312960' in Path(key+'.head').read_text().lower()
    assert out.stat().st_size==n
    print(key,lo,n,hashlib.sha256(out.read_bytes()).hexdigest(),flush=True)
items=[("gw.txt",None,142345),("hdr",0,14400)]
for f in [0,1,2,3,8,9,10,11]:
    start=f*2048**2+(2048**2-512**2 if f<4 else 0)
    items.append((f"p{f}",8640+40*start,40*512**2))
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    list(pool.map(read,items))