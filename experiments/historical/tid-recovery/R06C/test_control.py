import unittest
import numpy as np
import control as c
class Tests(unittest.TestCase):
    def test_known_snr_projection(self):
        rng=np.random.default_rng(4)
        h=rng.normal(size=8*c.FS);p=np.ones(2*c.FS+1)
        n=rng.normal(size=len(h));s=c.scaled(h,p,12)
        self.assertAlmostEqual(c.inner(s,s,p),144.,places=10)
        self.assertAlmostEqual(c.project(n+s,h,p)-c.project(n,h,p),12.,places=10)
    def test_zero(self):
        h=np.arange(8*c.FS,dtype=float)
        np.testing.assert_array_equal(c.scaled(h,np.ones(2*c.FS+1),0),np.zeros_like(h))
    def test_disjoint(self):
        self.assertEqual(len(c.OFFSETS),32)
        self.assertEqual(len(set(c.OFFSETS)),32)
        self.assertTrue(all(b-a>=8 for a,b in zip(c.OFFSETS,c.OFFSETS[1:])))
        self.assertGreater(c.OFFSETS[0]-4,-512)
        self.assertLess(c.OFFSETS[-1]+4,-64)
    def test_template_grid(self):
        t=np.linspace(-.62,.055,2770)
        h=c.resample_template(t,np.sin(2*np.pi*80*t))
        self.assertEqual(h.shape,(8*c.FS,))
        self.assertTrue(np.isfinite(h).all())
        self.assertTrue(np.all(h[:2*c.FS]==0))
        self.assertTrue(np.all(h[6*c.FS:]==0))
    def test_opposite_polarity(self):
        h=np.arange(8*c.FS,dtype=float)
        np.testing.assert_array_equal(c.polarity(h,-1),-h)
        np.testing.assert_array_equal(c.polarity(h,1),h)
        with self.assertRaises(ValueError):c.polarity(h,0)
    def test_wrong_receipt(self):
        import json
        r=json.loads((c.ROOT/'R05L/source-receipt.json').read_text())
        r['sources'][0]['event']='other'
        with self.assertRaisesRegex(ValueError,'GW150914 receipt mismatch'):
            c.validate_receipt(r)
if __name__=='__main__':unittest.main()
