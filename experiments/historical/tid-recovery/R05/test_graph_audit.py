import unittest
import graph_audit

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
if __name__=='__main__':unittest.main()
