import unittest
from spelling144 import *
class Turkish(unittest.TestCase):
    def test_letters(self):
        for a,b,k in [('gore','göre','turkish'),('Ankara','ankara','case'),('hukuk','hukukî','missing_letter'),('yasaa','yasa','extra_letter'),("TBMMnin","TBMM'nin",'apostrophe'),('bir konu','bir başka konu','missing_word'),('hak- kında','hakkında','line_hyphen'),('soru','soru.','punctuation')]:
            self.assertIn(k,edits(a,b))
    def test_safe(self):
        for t in ['Kanunilik','Kişisel emek','İşveren','Mahkeme']:
            a=review(t,'B',dict(combined=['dictionary_join'],reads={'scan':t},pixels={}),set(),Counter())
            self.assertFalse(a['priority']);self.assertIsNone(a['proposal'])
    def test_evidence(self):
        v=dict(combined=[],reads={'crop':'İki taraf'},pixels={})
        self.assertIsNone(review('İkitaraf','D',v,set(),Counter())['proposal'])
        v['pixels']={'İkitaraf':[dict(splits=[3])]}
        self.assertTrue(review('İkitaraf','D',v,set(),Counter())['proposal'])
        self.assertIsNone(review('İkitaraf','D',v,{'ikitaraf'},Counter())['proposal'])
    def test_fragment(self):
        for t in ['Bir hakkın kullanılması için','madde �','Sözleşme ve']:
            self.assertTrue(review(t,'stem',dict(combined=[],reads={},pixels={}),set(),Counter())['priority'])
    def test_person(self):
        v=dict(combined=[],reads={},pixels={})
        self.assertIn('party_join',review("Bteslim için C'ye gider",'B',v,set(),Counter(teslim=4))['reasons'])
    @unittest.skipUnless((HERE/'scores.json').exists(),'private review')
    def test_records(self):
        results=read(HERE/'review.json')
        self.assertEqual(len(results),1014)
        for o in results:
            self.assertFalse(o['publish'])
            self.assertEqual(set(o['fields']),set(F))
        for a in read(HERE/'spacing.json'):
            self.assertFalse(a['publish'])
            self.assertEqual(plain(a['original']).replace(' ',''),a['text'].replace(' ',''))
            self.assertTrue(a['sources'] and a['box']['gap'])
        m=read(HERE/'scores.json')['reference120']
        self.assertGreaterEqual(m['current'][0],m['previous'][0])
        self.assertLess(m['current'][1],m['previous'][1])
if __name__=='__main__':unittest.main()
