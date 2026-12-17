import unittest
from repair147 import *
class Guard(unittest.TestCase):
    def setUp(self):
        self.q=dict(id=1,stage='review',duplicate=False,stem='Hangisi?',choices=['a','b','c','d','e'],correct=0)
        self.p=dict(id=1,field='A',old='a',new='abc',publish=False)
    def test_conflict(self):
        self.assertEqual(decide('x',['A','B'])[1],'conflict')
        self.assertEqual(decide('x',['a b','a  b'])[1],None)
    def test_damage(self):
        for s in ['','A) başka','yeni Çözüm: A','kırık”','yeni. kelime','\ufffd']:
            self.assertIsNone(decide('eski',[s])[0],s)
        self.assertIsNone(decide('Millî',['Milli'])[0])
    def test_scope(self):
        for q in [dict(self.q,stage='adapted'),dict(self.q,duplicate=True)]:
            self.assertRaises(ValueError,apply,q,[self.p])
    def test_mismatch(self):
        for p in [dict(self.p,id=2),dict(self.p,old='z'),dict(self.p,field='correct'),dict(self.p,new='b'),dict(self.p,publish=True)]:
            self.assertRaises(ValueError,apply,self.q,[p])
        self.assertRaises(ValueError,apply,self.q,[self.p,self.p])
    def test_atomic(self):
        self.assertRaises(ValueError,apply,self.q,[self.p,dict(self.p,field='B')])
        self.assertEqual(self.q['choices'][0],'a')
        out=apply(self.q,[self.p])
        self.assertEqual(apply(out,[self.p],True),self.q)
        self.assertRaises(ValueError,apply,out,[self.p])
@unittest.skipUnless((DEST/'summary.json').exists(),'private inputs')
class Review(unittest.TestCase):
    def test_roundtrip(self):
        db=index(read(DIR/'snapshot.json'),lambda x:x['id'])
        drafts=index(read(DEST/'drafts.json'),lambda x:x['id'])
        log=read(DEST/'patches.json')
        self.assertEqual(set(drafts),{r['id'] for r in log})
        for r in log:
            i=r['id'];b=db[i];d=drafts[i]
            self.assertEqual(digest(b),r['original_sha'])
            self.assertEqual(digest(d),r['draft_sha'])
            out=apply(b,r['changes'])
            for name in ('stem','choices','correct','source','y','title','category','p'):self.assertEqual(d[name],out[name])
            self.assertEqual(apply(out,r['changes'],True),b)
            self.assertFalse(d['publish'] or d['verified'] or d['fresh'])
            self.assertTrue(d['held'])
            self.assertEqual(d['stage'],'review')
    def test_real(self):
        d=index(read(DEST/'drafts.json'),lambda a:a['id'])
        self.assertEqual(d[6298]['choices'][1],'15 gün')
        self.assertEqual(d[6292]['choices'][2],'II ve IV')
        self.assertTrue(d[5477]['choices'][0].startswith('Meclis '))
        self.assertNotIn('A seçeneği',d[6191]['choices'][4])
        self.assertNotIn('Milletin temsili',d[6051]['choices'][4])
        self.assertTrue({6193,5368,5655}.isdisjoint(d))
    def test_exclusions(self):
        holds={key(a) for a in read(DEST/'held.json')}
        changed=[key(p)for x in read(DEST/'patches.json')for p in x['changes']]
        self.assertEqual(len(changed),len(set(changed)))
        self.assertTrue(holds.isdisjoint(changed))
        self.assertEqual(len(changed),read(DEST/'summary.json')['changes'])
    def test_visual(self):
        prior={key(p):p['source']for p in read(BASE/'differences.json')}
        patched={key(p):p['new'] for x in read(DEST/'patches.json')for p in x['changes']}
        for k,v in prior.items():self.assertEqual(plain(patched[k]),plain(v))
if __name__=='__main__':unittest.main()
