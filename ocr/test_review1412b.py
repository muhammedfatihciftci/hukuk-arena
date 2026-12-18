from pathlib import Path
import sys, unittest
from review1412b import run,verify

root=Path(sys.argv.pop(1))
data=run(root)
q={r['id']:r for r in data['manual_review']}
o={(x['id'],x['choice']):x for x in data['options']}

class Audit(unittest.TestCase):
    def test_scope(self):
        self.assertEqual((len(q),len(o)),(861,4305))
        self.assertTrue(all(not r['publish_ready'] for r in q.values()))
    def test_changed(self):
        for i in (6077,6104):
            self.assertNotEqual(q[i]['current'],q[i]['exam_value'])
            self.assertEqual(q[i]['comparison'],'DEGISMIS')
    def test_multi(self):
        for i in (5573,6188,5587):
            self.assertGreaterEqual(len(q[i]['matches']),2)
            self.assertFalse(q[i]['single'])
    def test_proof(self):
        self.assertEqual(len(data['patches']),17)
        for p in data['patches']:
            self.assertTrue((root/p['proof']).exists())
            self.assertEqual(o[p['id'],p['option']]['text'],p['after'])
    def test_calendar(self):
        self.assertEqual(q[5369]['calendar'][0],'20110116')
        self.assertEqual(q[5367]['date_scope'],'MULTIPLE')
        self.assertEqual(q[6057]['calendar'][0],'20121230')
    def test_guard(self):
        with self.assertRaises(ValueError):verify(b'changed','bad')
    def test_priority(self):
        for row in data['priority']:
            self.assertEqual(row['matches'],[row['book']])
            self.assertFalse(row['issues'])
            self.assertTrue(row['calendar'])
    def test_hold(self):
        self.assertIsNone(q[6271]['current'])
        self.assertFalse(q[6072]['single'])
    def test_original(self):
        self.assertEqual(q[5369]['original']['official_key'],'D')
        self.assertEqual(q[5369]['book'],'A')
        self.assertIn('ORIGINAL_DIFFERENCE',q[5369]['issues'])
        self.assertEqual(len(data['original_checks']),34)
        self.assertFalse(q[5497]['single'])
    def test_replay(self):
        self.assertEqual(data,run(root))
    def test_hints(self):
        self.assertTrue(all(x['status']=='SEARCH_ONLY' for x in data['search_only']))
        self.assertTrue(all(not r['single'] for r in data['unresolved']))

if __name__=='__main__':
    unittest.main()
