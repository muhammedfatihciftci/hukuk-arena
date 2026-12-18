import unittest,sys,copy
from diff149 import *

args=sys.argv[1:]


class Test149(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=load(args[0])
        cls.out=Path(args[1])
        cls.live,cls.anchors=[json.loads((cls.out/f'{k}.json').read_bytes()) for k in ('live','anchors')]
        cls.data,cls.stats=run(cls.rows,cls.live,cls.anchors)

    def test_live(self):
        self.assertEqual(len(self.data),141)
        self.assertEqual(query(self.rows),(self.out/'dry_run.sql').read_text(encoding='utf8'))
        self.assertNotRegex(query(self.rows).lower(),r'\b(insert|drop|update|delete|alter|create)\b')

    def test_duplicate(self):
        with self.assertRaises(ValueError):run(self.rows,self.live[:-1]+self.live[:1],self.anchors)

    def test_stale(self):
        with self.assertRaises(ValueError):run(self.rows,[dict(self.live[0],live_sha='x')]+self.live[1:],self.anchors)

    def test_no_index_drift(self):
        changed=[r for r in self.data if r['selected']['changed']]
        self.assertEqual(len(changed),35)
        self.assertFalse(any(r['fields']['correct']['changed'] for r in changed))

    def test_drift_rejected(self):
        rows=copy.deepcopy(self.rows)
        q=next(x['evidence']['draft147'] for x in rows if x['evidence']['selected_review'])
        q['correct']=(q['correct']+1)%5
        with self.assertRaises(ValueError):run(rows,self.live,self.anchors)

    def test_special(self):
        q=next(x for x in self.data if x['id']==5368)
        self.assertEqual(q['fields']['correct'],pair(1,0))
        self.assertFalse(q['selected']['changed'])
        self.assertEqual(len(q['changed']),6)

    def test_no_publish(self):
        self.assertTrue(all(not q["publish_ready"] and q["status"]=="NEEDS_MANUAL_REVIEW" for q in self.data))

    def test_lossless(self):
        for q in self.data:
            for k in ('before','after'):
                parts=q['structure'][k]
                self.assertEqual(parts['prefix']+''.join(parts['items'])+parts['question'],q['fields']['stem'][k])
        self.assertEqual(len(self.stats['premises']),14)
        self.assertEqual(self.stats['fields'],229)

    def test_staging_static(self):
        up,down=staging(self.data,query(self.rows))
        self.assertEqual(json.loads(up.split('$ha149$')[1]),self.data)
        self.assertNotRegex(up.split('$ha149$')[0],r'(?i)\b(?:UPDATE|DELETE|ALTER|INSERT INTO)\s+(TABLE )?game_private\.questions')
        self.assertNotIn('game_private.questions',down)
        self.assertIn('RESTRICT;',down)
        self.assertIn(sha(up.split('$ha149$')[1]),down)

    def test_html(self):
        self.assertEqual(render(self.data).count('<details '),141)
        self.assertNotIn('<script',render(self.data).lower())


if __name__=='__main__':
    unittest.main(argv=[sys.argv[0]],verbosity=2)
