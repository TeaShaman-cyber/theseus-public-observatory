import unittest
import numpy as np
import long
class Tests(unittest.TestCase):
    def test_disjoint(self):
        spans=long.TRAIN+[(o-4,o+4) for o in long.OFFSETS]
        for i,(a,b) in enumerate(spans):
            for c,d in spans[i+1:]:self.assertTrue(b<=c or d<=a)
        self.assertEqual(len(long.TRAIN),128)
    def test_psd_min(self):
        rng=np.random.default_rng(1)
        blocks=[rng.normal(size=4*long.FS) for _ in range(64)]
        self.assertEqual(long.psd(blocks).shape,(2*long.FS+1,))
        with self.assertRaises(ValueError):long.psd(blocks[:63])
    def test_whiten(self):
        rng=np.random.default_rng(2)
        v=long.whiten(rng.normal(size=8*long.FS),np.ones(2*long.FS+1))
        self.assertEqual(v.shape,(8192,))
        self.assertAlmostEqual(float(np.mean(v*v)),1.)
    def test_quality_exclusion(self):
        dq=np.full(4096,127);inj=np.full(4096,23);dq[100]=0
        x=np.ones(4096*long.FS,dtype=np.float32)
        with self.assertRaises(ValueError):long.extract(x,dq,inj,0,0,100,104)
    def test_missing_provenance(self):
        from pathlib import Path
        self.assertEqual(long.availability(Path('/absent'),None),'MISSING_RECEIPT_AND_FILE')
        self.assertEqual(long.availability(Path('/absent'),{'status':'COMPLETE'}),'MISSING_FILE')
        self.assertEqual(long.availability(Path(__file__),None),'MISSING_RECEIPT')
    def test_failed_source_receipt(self):
        from pathlib import Path
        self.assertEqual(long.availability(Path(__file__),{'status':'FAILED'}),'RECEIPT_NOT_COMPLETE')
if __name__=='__main__':unittest.main()
