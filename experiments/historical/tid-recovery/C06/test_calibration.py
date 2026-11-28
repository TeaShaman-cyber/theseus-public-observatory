import unittest
import numpy as np
import calibration as c
class Checks(unittest.TestCase):
    def test_different_estimands(self):
        q=np.arange(-4.,4.01,.5)
        h=1-.1*q
        m=c.contrasts(h)
        self.assertAlmostEqual(m['wide_h'],.8)
        self.assertAlmostEqual(m['wide_alpha'],1.6)
        self.assertAlmostEqual(m['narrow_h'],.1)
        self.assertAlmostEqual(m['narrow_alpha'],.2)
    def test_randomization_rank_ties(self):
        self.assertEqual(c.rank_p(2,[0,1,2]),.5)
        self.assertEqual(c.rank_p(3,[0,1,2]),.25)
        self.assertEqual(c.rank_p(0,[0,1,2]),1)
if __name__=='__main__':unittest.main()
