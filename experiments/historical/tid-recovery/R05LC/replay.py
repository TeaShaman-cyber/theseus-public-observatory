"""Fixed R05L cohort extension; never overwrite first-event evidence."""
import hashlib
import json
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
bound=json.loads((HERE/'parent-sources.json').read_text())
if set(bound)!={'R05L/long.py','R05L/analysis-sources.json','R05L/source-receipt.json','R05L/result.json'}:raise ValueError('parent set mismatch')
for name,digest in bound.items():
    if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise ValueError('parent mismatch: '+name)
sys.path.insert(0,str(ROOT/'R05L'))
import long

def cohort(cache):
    plan=json.loads((ROOT/'R05/source-plan.json').read_text())['sources']
    first=json.loads((ROOT/'R05L/source-receipt.json').read_text())['sources'][0]
    if len(plan)!=10 or len({x['event'] for x in plan})!=10 or plan[0]['event']!=first['event']:raise ValueError('plan mismatch')
    rows=[]
    for s in plan:
        name=s['event']
        rp=HERE/(name+'-receipt.json')
        r=first if name==first['event'] else json.loads(rp.read_text()) if rp.is_file() else None
        path=cache/(name+'.hdf5')
        status=long.availability(path,r)
        if status!='READY':rows.append(dict(event=name,status=status));continue
        record=long.analyse(path,s,r)
        prior=(ROOT/'R05L/result.json') if name==first['event'] else HERE/(name+'-analysis.json')
        if prior.is_file():
            old=json.loads(prior.read_text())
            if name==first['event']:old=old['records'][0]
            if old!=record:raise ValueError('prior replay mismatch: '+name)
        rows.append(record)
    return summarize(rows,plan)

def summarize(rows,plan):
    expected=[v['event'] for v in plan]
    if len(expected)!=10 or len(set(expected))!=10 or [r['event'] for r in rows]!=expected:
        raise ValueError('cohort identity mismatch')
    methods={'db2','db3','mfdfa','mfdfa_narrow_alpha','mfdfa_wide_alpha'}
    for r in rows:
        if r['status']!='COMPLETE':continue
        windows=r['rows']
        if [v['offset'] for v in windows]!=list(long.OFFSETS) or any(set(v['contrast'])!=methods for v in windows):
            raise ValueError('window mismatch')
        ranks={k:sum(windows[i]['contrast'][k]<windows[1]['contrast'][k] for i in (0,2)) for k in methods}
        if r['ranks']!=ranks:raise ValueError('rank mismatch')
    complete=[r for r in rows if r['status']=='COMPLETE']
    sums={k:sum(r['ranks'][k] for r in complete) for k in complete[0]['ranks']} if len(complete)==10 else None
    return dict(case='R05LC',records=rows,complete=len(complete),rank_sums=sums,gate=(sums['db2']>=17 if sums is not None else None),inference='NONE')
if __name__=='__main__':
    Path('result.json').write_text(json.dumps(cohort(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False)+'\n')
