import unittest
import numpy as np
import pilot as p


class Invariants(unittest.TestCase):
    def test_parseval_even_odd_and_dc(self):
        for n in (63,64,8192):
            x=np.random.default_rng(n).normal(size=n)+2
            self.assertAlmostEqual(p.spectral_energy(x),float(x@x),places=8)

    def test_q2_and_q0_against_independent_lstsq(self):
        x=np.random.default_rng(1).normal(size=103)
        y=np.cumsum(x-x.mean())
        s=16
        blocks=[y[i:i+s] for i in range(0, len(x)-s+1,s)]
        blocks += [y[i-s:i] for i in range(len(x),s-1,-s)]
        a=np.column_stack([np.ones(s),np.arange(s),np.arange(s)**2])
        v=[]
        for b in blocks:
            v.append(np.mean((b-a@np.linalg.lstsq(a,b,rcond=None)[0])**2))
        v=np.array(v)
        f=p.fluctuations(x,[s],np.array([0.,2.]))[0]
        np.testing.assert_allclose(f,[np.exp(np.log(v).mean()/2),np.sqrt(v.mean())],rtol=1e-12)

    def test_width_affine_invariance_and_missing_rejection(self):
        x=np.random.default_rng(31).normal(size=p.N)
        a=p.metrics(x)
        b=p.metrics(5*x+9)
        np.testing.assert_allclose([a["width"],a["h2"]],[b["width"],b["h2"]],rtol=1e-9)
        for bad in (np.ones(p.N),np.full(p.N,np.nan),np.arange(5.)):
            with self.assertRaises(ValueError): p.metrics(bad)

    def test_iaaft_preserves_distribution_and_reports_error(self):
        x=np.random.default_rng(2).normal(size=512)
        y,error,iterations=p.iaaft(x,np.random.default_rng(3))
        np.testing.assert_array_equal(np.sort(x),np.sort(y))
        self.assertAlmostEqual(error,np.linalg.norm(abs(np.fft.rfft(x-x.mean()))-abs(np.fft.rfft(y-y.mean())))/np.linalg.norm(abs(np.fft.rfft(x-x.mean()))))
        self.assertLessEqual(iterations,150)
        self.assertFalse(np.array_equal(x,y))

    def test_entropy_duplicate_independent_and_xor(self):
        x=np.array([0,0,1,1]); y=np.array([0,1,0,1])
        self.assertAlmostEqual(p.mi(x,x),1)
        self.assertAlmostEqual(p.mi(x,y),0)
        z=x^y
        self.assertAlmostEqual(p.mi(x,z),0)
        self.assertAlmostEqual(p.cmi(x,z,y),1)
        self.assertAlmostEqual(p.cmi(x,y,x),0)

    def test_interpolation_preserves_observed_samples(self):
        x=np.array([1.,np.nan,np.nan,4.,5.])
        np.testing.assert_allclose(p.interpolate(x),[1,2,3,4,5])
        with self.assertRaises(ValueError): p.interpolate(np.array([np.nan,1.,2.]))

if __name__=="__main__": unittest.main()
