import unittest,sys
from text1410 import *
root=Path(sys.argv[1]) if __name__=='__main__' and len(sys.argv)>1 else None

@unittest.skipUnless(root,'private audit folder required')
class Phase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary=run(root)
        render(root)
        cls.p=root/'private'
        cls.fields=load(cls.p/'fields.json')
        cls.events=load(cls.p/'events.json')
        cls.db={r['question_id']:r for r in load(cls.p/'audit_manifest.json')['records']}
        cls.ledger=load(cls.p/'ledger.json')

    def test_scope(self):
        self.assertEqual(len(self.fields),441)
        self.assertEqual(len({x['id']for x in self.fields}),272)
        self.assertTrue(all(self.db[x['id']]['source_type']=='cikmis' for x in self.fields))

    def test_overlap(self):
        self.assertEqual(Counter(x['queue']for x in self.events),dict(remaining=402,held=33,extra=8))
        self.assertEqual(len(set((x['id'],x['field'])for x in self.events)),441)

    def test_priority(self):
        self.assertEqual([x['priority']for x in self.events],sorted(x['priority']for x in self.events))
        self.assertTrue(all(x['priority']==1 for x in self.events if 'polarity'in x['risks']))

    def test_no_activation(self):
        for name in ('manual_review','events','drafts','patches'):
            self.assertTrue(all(x['publish_ready'] is False for x in load(self.p/(name+'.json'))))

    def test_correct(self):
        for d in load(self.p/'drafts.json'):
            self.assertEqual(d['correct'],self.db[d['id']]['evidence']['snapshot']['correct'])
            self.assertEqual(len(set(d['choices'])),5)
            self.assertFalse(d['previous_legal_review_valid'])
            self.assertNotEqual(d['id'],5368)

    def test_evidence_rejected(self):
        x=self.ledger[0];r=self.db[x['id']];q=r['evidence']['snapshot']
        for bad in [dict(proof={}),dict(source_hash=''),dict(before=''),dict(proof={'wrong.png':'x'})]:
            with self.assertRaises(ValueError):checks(dict(x,**bad),r,q,root/'proof')

    def test_holds(self):
        held=load(self.p/'NEEDS_VISUAL_CHECK.json')
        self.assertEqual(held,[x for x in self.fields if x['outcome']=='NEEDS_VISUAL_CHECK'])
        self.assertTrue(all('PRINT_ERROR'not in x['errors'] or x in held for x in self.fields))
        self.assertTrue(all(x['note'] for x in held))

    def test_subjects(self):
        for tag,n in [('ticaret',128),('milletlerarasi',17)]:
            self.assertEqual(self.summary[tag]['old_failed'],n)

    def test_numbers(self):
        data={(x['id'],x['field']):x['after']for x in self.fields}
        self.assertEqual(data[6298,'A'],'10 gün')
        self.assertEqual(data[6302,'A'],'15 gün')
        self.assertIn('%5',data[6187,'stem'])
        self.assertIn('%10',data[6330,'stem'])

    def test_repeat(self):
        paths=[*self.p.glob('*.json'),root/'inceleme.html']
        before=list(map(sha,paths));run(root);render(root)
        self.assertEqual(before,list(map(sha,paths)))

if __name__=='__main__':unittest.main(argv=[sys.argv[0]],verbosity=2)
