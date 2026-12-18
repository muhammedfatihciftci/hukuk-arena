import sys
import unittest
from pathlib import Path
from key1411 import audit, inputs

ROOT = Path(sys.argv.pop(1))


class KeyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = audit(ROOT, inputs(ROOT))

    def test_open(self):
        rows = self.result['open32']
        self.assertEqual([sum(x['parsed']==s for x in rows)
                          for s in ('anchor','no_key','single')], [18,13,1])
        self.assertEqual([x['id'] for x in rows if x['snapshot']!=x['book']], [5368])

    def test_repeats(self):
        rows = self.result['repeated14']
        self.assertEqual(sum(x['note'].startswith('Aynı') for x in rows), 10)
        self.assertEqual(sum(x['note'].startswith('İki') for x in rows), 3)
        self.assertEqual([x['id'] for x in rows if 'Kutudaki' in x['note']], [6085])

    def test_legacy(self):
        rows = self.result['previous209']
        self.assertEqual(sum(x['prior'] in ('unresolved','conflict') for x in rows), 9)
        self.assertEqual({x['id'] for x in rows if x['text_open']}, {5362,5655})

    def test_scope(self):
        rows = self.result['manual_review']
        self.assertTrue(all(not x['publish_ready'] and x['needs_legal_check']
                            and x['offline']==x['book'] for x in rows))
        self.assertFalse(set(self.result['excluded153']) & {x['id'] for x in rows})
        self.assertEqual(sum(x['snapshot']==x['book'] for x in rows), 860)
        self.assertEqual(sum(x['phase']=='14.7' for x in self.result['changed51']),35)

    def test_replay(self):
        self.assertEqual(self.result, audit(ROOT, inputs(ROOT)))

    def test_tamper(self):
        for k, val in [('letter','C'),('uid','invalid'),('sha256','invalid')]:
            data = inputs(ROOT)
            v = data['visual'][0]
            (v['images'][0] if k=='sha256' else v)[k] = val
            with self.assertRaises(ValueError):
                audit(ROOT, data)

    def test_partial_replacement(self):
        data = inputs(ROOT)
        row = next(r for r in data['audit_manifest']['records'] if r['question_id']==5368)
        row['evidence']['special148']['choices'][2] = ''
        with self.assertRaises(ValueError):
            audit(ROOT, data)

    def test_wrong_index(self):
        data = inputs(ROOT)
        data['drafts'][0]['correct'] = -1
        with self.assertRaises(ValueError):
            audit(ROOT, data)


if __name__ == '__main__':
    unittest.main()
