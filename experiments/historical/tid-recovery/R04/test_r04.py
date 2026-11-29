import unittest
import numpy as np
import r04
class Tests(unittest.TestCase):
    def test_windows(self):
        w=r04.windows()
        self.assertEqual(len(w),13)
        self.assertEqual(w[6],(7,15*4096,17*4096))
        self.assertNotIn(6,[k for k,_,_ in w])
        self.assertNotIn(8,[k for k,_,_ in w])
    def test_masks(self):
        x=np.full(32,127)
        r04.validate_quality(x)
        x[7]=126
        with self.assertRaises(ValueError):r04.validate_quality(x)
    def test_normalization(self):
        x=np.random.default_rng(2).normal(size=8192)
        np.testing.assert_allclose(r04.normalize(x),r04.normalize(x*1e-21),rtol=1e-14,atol=1e-14)
    def test_bad_hash(self):
        with self.assertRaises(ValueError):r04.verify_bytes(b'bad','0'*64)
if __name__=='__main__':unittest.main()
