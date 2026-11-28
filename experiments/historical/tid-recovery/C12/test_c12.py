import unittest
import numpy as np
import pywt
import c12

class TestC12(unittest.TestCase):
    def test_haar_baseline(self):
        x=np.random.default_rng(3).normal(size=8192)
        a=c12.filtered_leaders(x,'haar')
        for s,v in c12.old.leaders(x).items():
            np.testing.assert_allclose(a[s],v,atol=1e-13,rtol=1e-13)
    def test_filter_oracle(self):
        x=np.random.default_rng(2).normal(size=128)
        a,d=c12.step(x,'db4')
        w=pywt.Wavelet('db4')
        for k in range((len(x)-8)//2+1):
            self.assertAlmostEqual(a[k],sum(x[2*k+i]*w.dec_lo[7-i] for i in range(8))/np.sqrt(2))
            self.assertAlmostEqual(d[k],sum(x[2*k+i]*w.dec_hi[7-i] for i in range(8))/np.sqrt(2))
        self.assertTrue(np.isnan(d[-1]))
    def test_local_cumulant(self):
        t=np.log([16,32,64,128,256,512])
        logs=[np.tile([-1.,1.],3)*np.sqrt(3-.4*z) for z in t]
        a=c12.stats(logs,t)
        self.assertAlmostEqual(a['c2'],-.4)
        self.assertAlmostEqual(a['local'],.2)
        self.assertAlmostEqual(a['tiny'],.2,places=6)
    def test_db4_polynomial(self):
        _,d=c12.step(np.arange(128.)**2,'db4')
        self.assertLess(np.nanmax(abs(d)),1e-10)
    def test_invalid(self):
        with self.assertRaises(ValueError):c12.stats([np.array([0.,np.nan])]*6,np.arange(6.))
if __name__=='__main__':unittest.main()
