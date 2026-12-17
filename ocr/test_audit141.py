"""Run public unit tests and the private regression suite when the snapshot exists."""
import unittest
from audit141 import *

class Unit(unittest.TestCase):
    def test_metrics(self):
        self.assertEqual(distance('kitap','kitaplar'),3)
        self.assertEqual(distance(['bir','iki'],['iki']),1)
        self.assertIsNone(ratio(0,0)[2])
        self.assertEqual(accuracy([('iş','is')])['TR'],[0,1,0])
    def test_clean(self):
        for t in ["Aile hukuku","K ile M arasında","İmza devri","Birbirleriyle","İşveren","Anayasa Mahkemesi","B Bankası","Kanun’un ilgili düzenlemesi","satın alması","alışveriş yapması","Devlet başkanı","Kişinin kendi iradesi"]:
            self.assertFalse(spell(t),t)
    def test_protected(self):
        for a,b,k in [('yanlıştır','doğrudur','polarity'),('en fazla','en az','scope'),('üç ay','üç gün','duration'),('6102 sayılı','6103 sayılı','law'),('II','III','roman'),('şirket A','şirket B','person'),('%3','3','number'),('istinaf','temyiz','term')]:
            self.assertIn(k,diff(a,b))
    def test_layout(self):
        self.assertIn('leak',spell('Çözüm: ...'))
        self.assertIn('mixed_order',spell('B) ilk C) ikinci'))
        self.assertIn('foreign',spell('Nedir? 4. Yeni'))
    def test_typography(self):
        for t in ['İmza- hakkı','şirketiçin©','işverenİşçi','söz leşme','yanlistir',"Kurum' un",'Anayasa ,','Ücretödeme','Dile Marasında']:
            self.assertTrue(spell(t),t)
    def test_ambiguity(self):
        self.assertNotEqual(token(['I','II']),token(['II','I']))
        self.assertEqual(plain("B’nin"),plain("B'nin"))

@unittest.skipUnless((DIR/'snapshot.json').exists(),'private source required')
class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db={q['id']:q for q in read(DIR/'snapshot.json')}
        cls.raw={uid(a):a for a in read('check835.json')}
        cls.link={x['id']:x['uid'] for x in read(DIR/'split.json')}
    def test_known_errors(self):
        cases={5371:{'stem':'letter_loss','A':'hyphen','B':'glued'},6001:{'B':'spacing'},6002:{'B':'entity_join'},6003:{'B':'entity_join','C':'glued'}}
        for i,expected in cases.items():
            a=self.raw[self.link[i]];fields=dict(zip(F,[a['stem'],*a['choices']]))
            for f,label in expected.items():self.assertIn(label,spell(fields[f]),(i,f))
        self.assertIn('glued',spell(self.db[6003]['choices'][1]))
        self.assertIn('glued',spell(self.db[6001]['choices'][4]))
    def test_previous_repairs(self):
        gold=read(DIR/'gold.json')
        for i,f in [(6001,'B'),(6002,'B'),(6003,'E')]:
            v=self.db[i]['choices'][ord(f)-65]
            self.assertEqual(plain(v),plain(gold[str(i)][f]))
            self.assertFalse(spell(v))
    def test_references(self):
        split=read(DIR/'split.json')
        self.assertGreaterEqual(len(split),120)
        self.assertGreaterEqual(sum(r['group']=='holdout' for r in split)/len(split),.30)
        self.assertEqual(len({r['uid'] for r in split}),len(split))
        self.assertEqual(len({compact(self.db[r['id']]['stem']) for r in split}),len(split))
        self.assertEqual(set(read(DIR/'gold.json')),set(str(r['id']) for r in split))
    def test_invariants(self):
        out=read(DIR/'audit.json')
        self.assertEqual({q['id'] for q in out},set(self.db))
        self.assertTrue(all(len(x['flags'])==12 for x in out))
        self.assertTrue(any('key_conflict' in x['flags']['answer'] for x in out if x['id']==5368))
        self.assertFalse(any(x['subject']=='Milletlerarası Kamu Hukuku' for x in out))
    def test_fixed_split(self):
        g=read(DIR/'gold.json')
        self.assertTrue(all(v['page_sha'] for v in g.values()))
        self.assertEqual(sum(len(v['labels']) for v in g.values()),read(DIR/'metrics.json')['metrics']['all']['precision'][1]+sum(read(DIR/'metrics.json')['metrics']['all']['matrix'][2:]))
if __name__=='__main__':unittest.main()

