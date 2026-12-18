import unittest
from unittest.mock import patch
import quality142 as m

class Rules(unittest.TestCase):
    def test_digits(self):
        self.assertIn('number_or_currency',m.checks('96 10','B',[]))
        self.assertNotIn('number_or_currency',m.checks('%10','B',[]))
    def test_names(self):
        self.assertIn('initial_join',m.checks('BPartisi','stem',[]))
        self.assertFalse(m.checks('B Partisi','stem',[]))
    def test_optional(self):
        with patch.dict(m.os.environ,{},clear=True):
            self.assertIsNone(m.local_morphology(['yargı']))
    def test_incomplete(self):
        with patch.dict(m.os.environ,{'ZEMBEREK_CLASSPATH':'mock','JJS':'mock'}),patch.object(m.subprocess,'run') as r:
            r.return_value.stdout=''
            with self.assertRaises(RuntimeError):m.local_morphology(['yargı'])

@unittest.skipUnless((m.OUT/'triage.json').exists(),'private review inputs required')
class Evidence(unittest.TestCase):
    def test_groups(self):
        ids=set(m.read(m.OUT/'unseen_gold.json'))
        self.assertEqual(len(ids),48)
        for group in ('final_gold','external_gold','more_gold','blind_gold','fresh_gold','reference120'):
            self.assertFalse(ids.intersection(m.read(m.OUT/(group+'.json'))))
        self.assertEqual(m.read(m.OUT/'unseen.json')['frozen'],m.sha(m.ROOT/'quality142.py'))
    def test_no_release(self):
        rows=m.read(m.OUT/'review.json')
        self.assertEqual(len(rows),1014)
        self.assertTrue(all(r['publish'] is False for r in rows+m.read(m.OUT/'proposals.json')))
    def test_scores(self):
        rows={q['id']:q for q in m.read(m.OUT/'review.json')}
        for name,expected in [('reference120',[62,13,1,643]),('final_gold',[15,0,0,33]),('unseen_gold',[6,0,9,33])]:
            gold=m.read(m.OUT/(name+'.json'))
            self.assertEqual(m.score(gold,rows)['current']['matrix'],expected)
            if name=='reference120':
                self.assertEqual(len(gold),120)
                self.assertTrue(all(g['key']==rows[int(i)]['answer']['db'] for i,g in gold.items()))
    def test_queue(self):
        self.assertEqual(m.read(m.OUT/'triage.json')['scores']['unseen_gold']['matrix'],[13,19,2,14])
        for p in m.read(m.OUT/'proposals.json'):
            self.assertEqual(p['action']=='inspect_print',m.plain(p['printed'])==m.plain(p['record']))

if __name__=='__main__':unittest.main()
