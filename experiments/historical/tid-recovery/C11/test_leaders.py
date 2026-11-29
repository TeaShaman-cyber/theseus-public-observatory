import unittest
import numpy as np
import leader_pilot as m

class Tests(unittest.TestCase):
    def test_brute_force_oracle(self):
        x=np.random.default_rng(123).normal(size=64)
        got=m.leaders(x)
        for s,v in got.items():
            expected=[]
            for k in range(1,len(x)//s-1):
                best=0.
                for z in (2**j for j in range(1,s.bit_length())):
                    for p in range((k-1)*s,(k+2)*s,z):
                        a=x[p:p+z//2].sum()
                        b=x[p+z//2:p+z].sum()
                        best=max(best,abs(a-b)/z)
                expected.append(best)
            np.testing.assert_allclose(v,expected,rtol=1e-14,atol=1e-14)
    def test_linear_profile(self):
        for s,v in m.leaders(np.arange(128.)).items():
            np.testing.assert_allclose(v,s/4)
    def test_constant_and_bad_inputs(self):
        for x in (np.ones(512),np.full(512,np.nan),np.arange(513.)):
            with self.assertRaises(ValueError):m.estimate(x,[16,32,64])
    def test_scale_and_offset(self):
        x=np.random.default_rng(123).normal(size=512)
        a=m.estimate(x,[16,32,64]);b=m.estimate(-3*x+2,[16,32,64])
        for k in a:
            self.assertAlmostEqual(a[k],b[k],places=11)
    def test_rank_ties(self):
        self.assertEqual(m.rank_p(2,[1,2,3]),.75)
        self.assertEqual(m.rank_p(4,[1,2,3]),.25)
if __name__=='__main__':unittest.main()
