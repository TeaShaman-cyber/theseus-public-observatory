import unittest
import numpy as np
import c15
class Tests(unittest.TestCase):
    def test_marginal_and_error(self):
        x=np.random.default_rng(1).normal(size=8192)
        y,e,i=c15.surrogate(x,np.random.default_rng(2))
        self.assertTrue(np.array_equal(np.sort(x),np.sort(y)))
        self.assertAlmostEqual(e,c15.relative_error(x,y),places=14)
        self.assertTrue(1<=i<=150)
    def test_invalid(self):
        for x in (np.ones(8192),np.array([0.,np.nan]),np.zeros((2,2))):
            with self.assertRaises(ValueError):c15.surrogate(x,np.random.default_rng(2))
    def test_duplicate_fails(self):
        x=np.arange(8.)
        self.assertFalse(c15.accept(x,[x.copy()],[0.]))
        self.assertFalse(c15.accept(x,[x[::-1],x[::-1]],[0.,0.]))
    def test_exact_gate(self):
        x=np.arange(8.)
        self.assertTrue(c15.accept(x,[x[::-1]],[.02]))
        self.assertFalse(c15.accept(x,[x[::-1]],[.020001]))
    def test_paired_bandpass_input(self):
        from scipy.signal import butter,sosfiltfilt
        x=c15.draw(0,0)
        y=sosfiltfilt(butter(4,[20,300],fs=4096,btype='bandpass',output='sos'),x)
        np.testing.assert_array_equal(c15.draw(4,0),y/np.sqrt(np.mean(y*y)))
if __name__=='__main__':unittest.main()
