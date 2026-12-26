import unittest
import graph_audit
import json
from pathlib import Path

class Tests(unittest.TestCase):
    def test_current_graph(self):
        result=graph_audit.verify(graph_audit.build())
        self.assertTrue(result['pass_'])
        self.assertEqual(result['same_event_shared_raw_counts'],[7])
        self.assertEqual(result['narrow_width_derived_count'],30)
        self.assertEqual(result['cross_event_rank_pairs'],1125)
    def test_overlap_detected(self):
        g=graph_audit.build()
        g['spans'][1]=g['spans'][0]
        result=graph_audit.verify(g)
        self.assertFalse(result['pass_'])
        self.assertGreater(result['overlap_edges'],0)
    def test_cycle_rejected(self):
        g=graph_audit.build()
        a,b=g['edges'][0]
        g['edges'].append([b,a])
        with self.assertRaisesRegex(ValueError,'cycle'):graph_audit.verify(g)
    def test_truncated_records_fail(self):
        r=json.loads(Path('result.json').read_text())
        r['records'].pop()
        with self.assertRaisesRegex(ValueError,'event identity set mismatch'):
            graph_audit.build(r)
    def test_wrong_event_identity_fails(self):
        r=json.loads(Path('result.json').read_text())
        r['records'][0]['event']='unknown'
        with self.assertRaisesRegex(ValueError,'event identity set mismatch'):
            graph_audit.build(r)
    def test_truncated_graph_fails(self):
        g=graph_audit.build()
        g['groups'].pop()
        self.assertFalse(graph_audit.verify(g)['pass_'])
    def test_incomplete_payloads_rejected(self):
        import copy
        original=json.loads(Path('result.json').read_text())
        for field,value in [('status','EXCLUDED'),('gps',0),('url','wrong'),('sha256','0'*64),('rows',[]),('ranks',{})]:
            with self.subTest(field=field):
                r=copy.deepcopy(original);r['records'][0][field]=value
                with self.assertRaises(ValueError):graph_audit.build(r)
        r=copy.deepcopy(original);r['records'][0]['rows'][0]['contrast'].pop('db2')
        with self.assertRaises(ValueError):graph_audit.build(r)
        r=copy.deepcopy(original);r['records'][0]['ranks']['db2']=9
        with self.assertRaises(ValueError):graph_audit.build(r)
    def test_missing_hashes(self):
        r=json.loads(Path('result.json').read_text())
        r['records'][0]['rows'][0].pop('input_sha256')
        with self.assertRaises(ValueError):graph_audit.build(r)
        r=json.loads(Path('result.json').read_text())
        r['records'][0]['training_sha256']=['bad']*4
        with self.assertRaises(ValueError):graph_audit.build(r)
    def test_aggregate(self):
        r=json.loads(Path('result.json').read_text())
        r['rank_sums']['db2']=20;r['gate']=True
        with self.assertRaises(ValueError):graph_audit.build(r)
        r=json.loads(Path('result.json').read_text());r['gate']=True
        with self.assertRaises(ValueError):graph_audit.build(r)
    def test_rank_cardinality(self):
        g=graph_audit.build()
        for x in g['groups']:x['ranks']=x['ranks'][:1]
        self.assertFalse(graph_audit.verify(g)['pass_'])
if __name__=='__main__':unittest.main()
