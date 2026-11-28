import unittest
import numpy as np
import factorial as f
import baseline as b
class Checks(unittest.TestCase):
    def test_p2_matches_baseline(self):
        x=np.random.default_rng(42).normal(size=103)
        np.testing.assert_allclose(f.fluct(x,[16,24],b.Q,2),b.fluctuations(x,[16,24],b.Q),rtol=1e-11)
    def test_independent_linear_fit(self):
        x=np.random.default_rng(1).normal(size=103)
        y=np.cumsum(x-x.mean())
        for p in (1,2,3):
            s=16;k=len(x)//s;t=np.arange(s)
            blocks=np.concatenate([y[:k*s].reshape(k,s),y[-k*s:].reshape(k,s)])
            v=[np.mean((z-np.polyval(np.polyfit(t,z,p),t))**2) for z in blocks]
            self.assertAlmostEqual(f.fluct(x,[s],np.array([2.]),p)[0,0],np.sqrt(np.mean(v)),places=11)
    def test_quadratic_tau_and_two_point_rejection(self):
        q=np.arange(-2,2.1,.5); h=1-.1*q
        self.assertAlmostEqual(f.width(q,h),.8)
        with self.assertRaises(ValueError):f.width(np.array([-.5,.5]),np.array([.9,1.1]))
    def test_marginal(self):
        x=np.arange(100.); y=f.shuffle(x,42)
        np.testing.assert_array_equal(np.sort(y),x)
        self.assertFalse(np.array_equal(x,y))
if __name__=='__main__':unittest.main()
