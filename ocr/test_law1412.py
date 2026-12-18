import unittest,sys
from pathlib import Path
from law1412 import build,load
from tempfile import TemporaryDirectory

root=Path(sys.argv.pop(1))
result=build(root)
rows={q['id']:q for q in result['manual_review']}
opts={(x['id'],x['option']):x for x in result['options']}


class Audit(unittest.TestCase):
    def test_count(self):
        self.assertEqual((len(rows),len(opts)),(861,4305))

    def test_hold(self):
        self.assertTrue(all(not q['publish_ready'] and q['status']=='NEEDS_MANUAL_REVIEW'
                            and q['historical_proof']=='PENDING' for q in rows.values()))

    def test_change(self):
        self.assertTrue(opts[6104,'D']['exam_match'])
        self.assertFalse(opts[6104,'D']['current_match'])
        self.assertTrue(opts[6104,'A']['current_match'])
        self.assertEqual({i for i,r in rows.items() if r['comparison']=='DEGISMIS'},
                         {5369,5802,6104})

    def test_unknown(self):
        for i in [6058,6072,6298,6302,6085]:
            self.assertFalse(rows[i]['unique'])
        self.assertIsNone(opts[6058,'A']['current_match'])

    def test_articles(self):
        self.assertEqual(opts[5357,'B']['articles'],['54/1'])
        self.assertEqual(opts[5357,'C']['articles'],['74/1'])
        self.assertTrue(all(x['version']==rows[x['id']]['version'] for x in result['links']))

    def test_choice(self):
        for q in result['review_candidates']:
            self.assertEqual([k for k in 'ABCDE' if opts[q['id'],k]['current_match']],[q['book']])
            self.assertEqual([k for k in 'ABCDE' if opts[q['id'],k]['exam_match']],[q['book']])

    def test_integrity(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'input'
            folder.mkdir()
            (folder/'questions.json').write_bytes(b'[]')
            with self.assertRaises(ValueError):
                load(Path(tmp),'questions.json')

    def test_replay(self):
        self.assertEqual(build(root),result)

    def test_sql_guards(self):
        up=(root/'code/up1412.sql').read_text().lower()
        self.assertIn('enable row level security',up)
        self.assertIn('revoke all',up)
        self.assertNotIn('update game_private.questions',up)
        self.assertIn('RAISE EXCEPTION',(root/'code/down1412.sql').read_text())


if __name__=='__main__':
    unittest.main()
