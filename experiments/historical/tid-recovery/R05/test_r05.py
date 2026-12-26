import unittest
import tempfile
import json
import pathlib
import shutil
import h5py
import numpy as np
import r05
class Tests(unittest.TestCase):
    def test_disjoint_windows(self):
        spans=r05.TRAIN+[(k-2,k+2) for k in r05.OFFSETS]
        for i,(a,b) in enumerate(spans):
            for c,d in spans[i+1:]: self.assertTrue(b<=c or d<=a)
    def test_quality(self):
        r05.check_quality(np.full(4,127),np.full(4,23))
        with self.assertRaises(ValueError):r05.check_quality(np.full(4,125),np.full(4,23))
        with self.assertRaises(ValueError):r05.check_quality(np.full(4,127),np.full(4,22))
    def test_rank_counts(self):
        a=r05.null_counts(10)
        self.assertEqual(sum(a),59049)
        self.assertEqual(sum(a[17:]),276)
        self.assertEqual(a,a[::-1])
    def test_whiten_shape(self):
        rng=np.random.default_rng(2)
        p=r05.psd([rng.normal(size=4*r05.FS) for _ in range(4)])
        v=r05.whiten(rng.normal(size=4*r05.FS),p)
        self.assertEqual(v.shape,(8192,))
        self.assertTrue(np.isfinite(v).all())
        self.assertAlmostEqual(float(np.mean(v*v)),1.)
    def test_bad_psd(self):
        with self.assertRaises(ValueError):r05.psd([np.zeros(4*r05.FS)]*4)
    def test_replaced_valid_hdf5_rejected(self):
        root=pathlib.Path(__file__).resolve().parent
        plan=json.loads((root/'source-plan-short.json').read_text())['sources'][0]
        receipt=json.loads((root/'source-receipt.json').read_text())['sources'][0]
        with tempfile.TemporaryDirectory() as d:
            src=root/receipt['repo_relative_path']
            path=pathlib.Path(d)/src.name
            shutil.copyfile(src,path)
            with h5py.File(path,'r+') as f:
                f['strain/Strain'][0] *= 2
            with self.assertRaisesRegex(ValueError,'source checksum mismatch'):
                r05.load(path,plan,receipt)

    def test_failed_receipt(self):
        root=pathlib.Path(__file__).resolve().parent
        plan=json.loads((root/'source-plan-short.json').read_text())['sources'][0]
        receipt=json.loads((root/'source-receipt.json').read_text())['sources'][0]
        receipt['status']='FAILED'
        with self.assertRaisesRegex(ValueError,'source receipt not complete'):
            r05.load(root/receipt['repo_relative_path'],plan,receipt)

    def test_estimator_hash_mismatch(self):
        root=pathlib.Path(__file__).resolve().parent
        expected=json.loads((root/'estimator-sources.json').read_text())
        with tempfile.TemporaryDirectory() as d:
            dest=pathlib.Path(d)
            for name in expected:
                path=dest/name;path.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(root.parent/name,path)
            r05.verify_estimator_sources(dest,expected)
            path=dest/next(iter(expected));path.write_bytes(path.read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'estimator source checksum mismatch'):
                r05.verify_estimator_sources(dest,expected)

    def test_bounded_read(self):
        from unittest.mock import Mock
        path=Mock();path.stat.return_value.st_size=3000000
        with self.assertRaisesRegex(ValueError,'source checksum mismatch'):
            r05.read_source(path,100)
        path.open.assert_not_called()
        path.stat.return_value.st_size=100
        from io import BytesIO
        f=BytesIO(b'x'*101)
        path.open.return_value=f
        with self.assertRaisesRegex(ValueError,'source checksum mismatch'):
            r05.read_source(path,100)
    def test_missing_identity(self):
        r=json.loads(pathlib.Path('source-receipt.json').read_text())['sources'][0]
        v=r05.unavailable(r)
        self.assertEqual(v['status'],'UNAVAILABLE')
        for k in ('event','url','gps','gps_start','bytes','sha256'):
            self.assertEqual(v[k],r[k])
if __name__=='__main__':unittest.main()
