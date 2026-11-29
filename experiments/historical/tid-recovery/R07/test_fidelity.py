import unittest
import numpy as np
import fidelity as f
class Tests(unittest.TestCase):
    def test_parseval(self):
        for n in (7,8,8192):
            x=np.random.default_rng(n).normal(size=n)
            y=x[::-1].copy()+.2*np.arange(n)
            full=lambda a:abs(np.fft.fft(a-a.mean()))
            a,b=full(x),full(y)
            np.testing.assert_allclose(f.errors(x,y)[1],np.linalg.norm(a-b)/np.linalg.norm(a),rtol=1e-14,atol=1e-14)
    def test_gate(self):
        x=np.arange(8.)
        y=x[::-1]
        self.assertTrue(f.accept(x,[y],[.02]))
        self.assertFalse(f.accept(x,[y],[.020001]))
        self.assertFalse(f.accept(x,[y,y],[0.,0.]))
        self.assertFalse(f.accept(x,[x],[0.]))
        self.assertFalse(f.accept(x,[y+.1],[0.]))
    def test_input_mismatch(self):
        with self.assertRaises(ValueError):f.check_hash(np.arange(8.),'0'*64)
if __name__=='__main__':unittest.main()
