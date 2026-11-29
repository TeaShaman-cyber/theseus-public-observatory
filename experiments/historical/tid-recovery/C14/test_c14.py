import unittest
import numpy as np
import c14
class Tests(unittest.TestCase):
    def test_rank_ties(self):
        self.assertEqual(c14.rank(1,[0,1,2]),.75)
        self.assertEqual(c14.rank(3,[0,1,2]),.25)
    def test_seed_domains(self):
        a=c14.draw(2,0)
        np.testing.assert_array_equal(a,c14.draw(2,0))
        self.assertFalse(np.array_equal(a,c14.draw(2,0,0)))
        self.assertFalse(np.array_equal(c14.draw(2,0,0),c14.draw(2,0,1)))
    def test_primary_same_kernel(self):
        x=c14.draw(3,0)
        a=c14.estimate(x)
        self.assertAlmostEqual(a['db2'],c14.prev.analyse(np.cumsum(x-x.mean()))['db2_native']['moment'],places=12)
    def test_invalid(self):
        with self.assertRaises(ValueError):c14.estimate(np.zeros(8192))
if __name__=='__main__':unittest.main()
