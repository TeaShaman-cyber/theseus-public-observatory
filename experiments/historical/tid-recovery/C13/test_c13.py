import unittest
import numpy as np
import c13

class TestC13(unittest.TestCase):
    def test_three_tap_oracle(self):
        x=np.random.default_rng(42).normal(size=64)
        for name,weights in c13.FIR.items():
            got=c13.diagnostic(x,name)
            for s,a in got.items():
                for k,v in enumerate(a,1):
                    values=[]
                    valid=True
                    for z in (2**j for j in range(1,s.bit_length())):
                        for p in range((k-1)*s,(k+2)*s,z):
                            m=z//2
                            if p+3*m>len(x):
                                valid=False
                                continue
                            means=[x[p+i*m:p+(i+1)*m].mean() for i in range(3)]
                            values.append(abs(np.dot(weights,means)))
                    if valid:self.assertAlmostEqual(v,max(values),places=13)
                    else:self.assertTrue(np.isnan(v))
    def test_linear_annihilation(self):
        x=np.arange(1024.)
        for name in ('d2','db2','db3','db4'):
            a=c13.bank(x,name)
            self.assertLess(np.max(np.abs(a[16][np.isfinite(a[16])])),1e-10)
        self.assertGreater(np.nanmin(c13.bank(x,'d1')[16]),1.)
    def test_same_support(self):
        x=np.random.default_rng(1).normal(size=8192)
        for s in c13.prev.SCALES:
            np.testing.assert_array_equal(np.isfinite(c13.bank(x,'d1')[s]),np.isfinite(c13.bank(x,'d2')[s]))
    def test_identity(self):
        x=c13.prev.old.f.CLASSES[3][1](np.random.default_rng(7))
        self.assertLess(c13.identity_error(x),1e-12)
    def test_trend_invariance(self):
        x=np.random.default_rng(2).normal(size=8192)
        y=np.cumsum(x-x.mean())
        for name in ('d2','db2','db3','db4'):
            a=c13.bank(y,name);b=c13.bank(y+np.arange(len(y)),name)
            for s in c13.prev.SCALES:
                np.testing.assert_allclose(a[s],b[s],atol=1e-10,rtol=1e-10,equal_nan=True)
if __name__=='__main__':unittest.main()
