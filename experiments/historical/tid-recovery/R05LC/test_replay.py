import copy
import json
import unittest
from pathlib import Path
import replay
class Tests(unittest.TestCase):
    def setUp(self):
        self.rows=json.loads(Path('result.json').read_text())['records']
        self.plan=json.loads(Path('../R05/source-plan.json').read_text())['sources']
    def test_complete(self):
        out=replay.summarize(self.rows,self.plan)
        self.assertEqual(out['rank_sums'],{'db2':10,'db3':13,'mfdfa':6,'mfdfa_narrow_alpha':6,'mfdfa_wide_alpha':13})
        self.assertIs(out['gate'],False)
    def test_incomplete(self):
        rows=copy.deepcopy(self.rows);rows[-1]={'event':rows[-1]['event'],'status':'MISSING_FILE'}
        out=replay.summarize(rows,self.plan)
        self.assertEqual(out['complete'],9)
        self.assertIsNone(out['rank_sums']);self.assertIsNone(out['gate'])
    def test_duplicate(self):
        rows=copy.deepcopy(self.rows);rows[-1]=rows[0]
        with self.assertRaisesRegex(ValueError,'identity'):replay.summarize(rows,self.plan)
    def test_invalid_rank(self):
        rows=copy.deepcopy(self.rows);rows[0]['ranks']['db2']=2
        with self.assertRaisesRegex(ValueError,'rank'):replay.summarize(rows,self.plan)
if __name__=='__main__':unittest.main()
