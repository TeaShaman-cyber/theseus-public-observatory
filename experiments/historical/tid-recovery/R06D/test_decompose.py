import unittest
import numpy as np
import decompose as d
class Tests(unittest.TestCase):
    def test_original_metrics(self):
        x=np.random.default_rng(17).normal(size=8192)
        a=d.decomp(x);b=d.c.metrics(x)
        for k in ('db2','db3','mfdfa'):
            self.assertAlmostEqual(a[k]['D'],b[k],places=11)
        self.assertAlmostEqual(a['wide']['width'],b['mfdfa_wide_alpha'],places=11)
    def test_width_identity(self):
        q=d.Q;h=.6+.2*q
        a=d.describe(h)
        self.assertAlmostEqual(a['D'],-.2)
        self.assertAlmostEqual(a['width'],4.)
        self.assertAlmostEqual(a['width_q1'],.8)
    def test_scale_invariance(self):
        x=np.random.default_rng(18).normal(size=8192)
        a=d.decomp(x);b=d.decomp(3*x)
        for k in a:np.testing.assert_allclose(a[k]['h'],b[k]['h'],atol=1e-11,rtol=0)
if __name__=='__main__':unittest.main()
