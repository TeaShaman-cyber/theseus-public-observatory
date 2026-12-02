"""Declared data-flow graph from R05-S constants and recorded event identities.

Edges express computational dependence, not a causal/probabilistic DAG.
"""
import hashlib
import itertools
import json
import math
import re
from pathlib import Path
import r05

METHODS=('db2','db3','mfdfa','mfdfa_narrow_alpha','mfdfa_wide_alpha')

def digest_valid(value):
    return isinstance(value,str) and re.fullmatch(r'[0-9a-f]{64}',value) is not None

def build(result=None):
    if result is None:result=json.loads(Path('result.json').read_text())
    plan=json.loads(Path('source-plan-short.json').read_text())['sources']
    expected={r['event'] for r in plan}
    actual=[r['event'] for r in result['records']]
    if result['complete']!=10 or len(expected)!=10 or len(actual)!=10 or set(actual)!=expected:
        raise ValueError('event identity set mismatch')
    receipts=json.loads(Path('source-receipt.json').read_text())['sources']
    by_plan={r['event']:r for r in plan}
    by_receipt={r['event']:r for r in receipts}
    if len(receipts)!=10 or set(by_receipt)!=expected:
        raise ValueError('receipt identity set mismatch')
    for row in result['records']:
        event=row['event'];spec=by_plan[event];receipt=by_receipt[event]
        if row.get('status')!='COMPLETE' or receipt.get('status')!='COMPLETE':
            raise ValueError('incomplete record')
        for field in ('event','gps','gps_start','url','sha256','bytes'):
            if row.get(field)!=receipt.get(field):
                raise ValueError('record source identity mismatch: '+field)
        if row['gps']!=spec['gps'] or row['gps_start']!=spec['strain']['GPSstart'] or row['url']!=spec['strain']['url']:
            raise ValueError('record plan identity mismatch')
        rows=row.get('rows',[])
        if [v.get('offset') for v in rows]!=list(r05.OFFSETS):
            raise ValueError('record offset mismatch')
        t=math.floor(row['gps'])
        for v in rows:
            if v.get('gps_start')!=t+v['offset']-1 or v.get('gps_end')!=t+v['offset']+1:
                raise ValueError('record window mismatch')
            if not all(digest_valid(v.get(k)) for k in ('input_sha256','whitened_sha256')):
                raise ValueError('window digest missing or invalid')
            metrics=v.get('contrast',{})
            if set(metrics)!=set(METHODS) or not all(math.isfinite(x) for x in metrics.values()):
                raise ValueError('record metric mismatch')
            if metrics['mfdfa_narrow_alpha']!=2*abs(metrics['mfdfa']):
                raise ValueError('derived metric mismatch')
        ranks={k:sum(rows[i]['contrast'][k]<rows[1]['contrast'][k] for i in (0,2)) for k in METHODS}
        if row.get('ranks')!=ranks:
            raise ValueError('record rank mismatch')
        if len(row.get('training_sha256',[]))!=4 or not all(digest_valid(v) for v in row['training_sha256']) or not digest_valid(row.get('psd_sha256')):
            raise ValueError('record training provenance missing')
    aggregate={k:sum(row['ranks'][k] for row in result['records']) for k in METHODS}
    if result.get('rank_sums')!=aggregate or result.get('gate') is not (aggregate['db2']>=17) or result.get('critical')!=17:
        raise ValueError('aggregate mismatch')
    nodes=[];edges=[];spans=[];groups=[];sums={}
    def node(label):
        nodes.append(label);return len(nodes)
    def link(a,b):edges.append([a,b])
    for method in METHODS:sums[method]=node('sum/'+method)
    for row in result['records']:
        event=row['event'];t=math.floor(row['gps'])
        record=node(event+'/source');p=node(event+'/PSD')
        roots=[];windows=[];metrics={m:[] for m in METHODS}
        for a,b in r05.TRAIN:
            v=node(f'{event}/train/{a}')
            roots.append(v);spans.append([t+a,t+b]);link(record,v);link(v,p)
        for offset in r05.OFFSETS:
            raw=node(f'{event}/raw/{offset}');roots.append(raw);spans.append([t+offset-2,t+offset+2])
            link(record,raw);w=node(f'{event}/whitened/{offset}');windows.append(w)
            link(raw,w);link(p,w)
            for m in METHODS:
                v=node(f'{event}/{offset}/{m}')
                link(metrics['mfdfa'][-1] if m=='mfdfa_narrow_alpha' else w,v)
                metrics[m].append(v)
        ranks=[]
        for m in METHODS:
            v=node(event+'/rank/'+m);ranks.append(v)
            for a in metrics[m]:link(a,v)
            link(v,sums[m])
        groups.append(dict(record=record,psd=p,roots=roots,windows=windows,ranks=ranks,metrics=[metrics[m] for m in METHODS]))
    return dict(nodes=nodes,edges=edges,spans=spans,groups=groups,sums=list(sums.values()),
                bindings={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in ('r05.py','result.json','source-plan-short.json','source-receipt.json','estimator-sources.json')})

def verify(g):
    parents={i:set() for i in range(1,len(g['nodes'])+1)}
    for a,b in g['edges']:parents[b].add(a)
    def ancestors(v,path=frozenset()):
        if v in path:raise ValueError('cycle')
        return {v}.union(*(ancestors(p,path|{v}) for p in parents[v]))
    anc={v:ancestors(v) for v in parents}
    overlaps=sum(max(a,c)<min(b,d) for (a,b),(c,d) in itertools.combinations(g['spans'],2))
    same=[];cross=[];psd_reach=[];narrow=[]
    for i,x in enumerate(g['groups']):
        same.extend(len(anc[a]&anc[b]&set(x['roots'])) for a,b in itertools.combinations(x['ranks'],2))
        for y in g['groups'][i+1:]:
            cross.extend(len(anc[a]&anc[b]) for a,b in itertools.product(x['ranks'],y['ranks']))
        psd_reach.append(sum(x['psd'] in anc[v] for v in g['sums']))
        narrow.extend(a in anc[b] for a,b in zip(x['metrics'][2],x['metrics'][3]))
    return dict(vertices=len(parents),edges=len(g['edges']),acyclic=True,overlap_edges=overlaps,
                same_event_rank_pairs=len(same),same_event_shared_raw_counts=sorted(set(same)),
                cross_event_rank_pairs=len(cross),cross_event_shared_ancestor_counts=sorted(set(cross)),
                sums_reachable_from_each_psd=psd_reach,narrow_width_derived_count=sum(narrow),
                pass_=len(g['groups'])==10 and len(g['spans'])==70 and len(g['sums'])==5 and all(len(x['ranks'])==5 and len(set(x['ranks']))==5 and len(x['roots'])==7 and len(x['windows'])==3 and len(x['metrics'])==5 and all(len(m)==3 for m in x['metrics']) for x in g['groups']) and len(same)==100 and len(cross)==1125 and len(narrow)==30 and all(v==7 for v in same) and not any(cross) and not overlaps and all(v==5 for v in psd_reach) and all(narrow))

def wl(v):
    if isinstance(v,list):return '{'+','.join(map(wl,v))+'}'
    if isinstance(v,int):return str(v)
    raise TypeError(v)

def main():
    g=build();expected=verify(g)
    expected['pass']=expected.pop('pass_')
    Path('graph-input.json').write_text(json.dumps(g,sort_keys=True,indent=2)+'\n')
    Path('graph-python.json').write_text(json.dumps(expected,sort_keys=True,indent=2)+'\n')
    template=Path('graph-audit.template.wl').read_text()
    values={'__N__':len(g['nodes']),'__EDGES__':g['edges'],'__SPANS__':g['spans'],
            '__GROUPS__':[[x[k] for k in ('record','psd','roots','windows','ranks','metrics')] for x in g['groups']],
            '__SUMS__':g['sums']}
    for key,val in values.items():
        if template.count(key)!=1:raise ValueError('template placeholder mismatch')
        template=template.replace(key,wl(val))
    Path('graph-audit.wl').write_text(template)
if __name__=='__main__':main()
