"""Run from the private working directory after engine142.py."""
import unittest
from score142 import *

class Unit142(unittest.TestCase):
    def test_clean(self):
        lex,_=dictionary([],set())
        for t in ["İşveren", "Kişi hürriyeti", "Başkanvekili", "İşverenin yükümlülükleri", "İş sözleşmesi", "Avukatlık", "Yalnız II", "1 yıl", "C ve D", "Özel hukuk", "Kamu düzeni"]:
            self.assertFalse(flags(t,lex,'B'),t)
    def test_boundaries(self):
        for t in ["4Mart", "23gün", "PveY", "S,Dden", "işçidurumunda", "Davanın süresi .", "Şirket#*devir", "7 ay içind", "B seçeneği yanlıştır:"]:
            self.assertTrue(flags(t,set(),'A'),t)
    def test_duplicates(self):
        def q(i,opts,c):return dict(id=i,stem="Örnek soru?",correct=c,choices=list(opts),duplicate=False)
        peers=duplicates([q(1,'ABCDE',0),q(2,'BADCE',1),q(3,'ABCDE',1),q(4,'ABCDF',0),q(5,'ABCDE',0)])
        self.assertEqual(dict(peers[1]),{2:'reordered',3:'answer_conflict',4:'different_content',5:'exact'})
    def test_same_book(self):
        q=dict(id=1,stem="Genel kural nedir?",choices=list("ABCDE"),stage='review',issues=[],reports=0,held=True,fresh=True,duplicate=False,title='Örnek',uid='a')
        old=dict(key='A',answer_source='A',flags={'year':[]},signals=[],law_evidence=False)
        r=review(q,{'sources':[['scan',{'stem':q['stem']}],['crop',{'stem':q['stem']}]]},{},set(),[],old)
        self.assertEqual(r['source']['family'],'single_book')
        self.assertEqual(r['answer']['independent'],'unknown')
        self.assertFalse(r['publish'])

@unittest.skipUnless((OUT/'audit.json').exists(),'private snapshot required')
class Real142(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out={v['id']:v for v in read(OUT/'audit.json')}
    def test_scope(self):
        self.assertEqual(set(self.out),{v['id']for v in read(DIR/'snapshot.json')})
        self.assertTrue(all(not o['publish'] for o in self.out.values()))
        self.assertEqual(len(priority()),93)
    def test_known(self):
        for i,f in [(5371,'B'),(6001,'E'),(6003,'C'),(6292,'A'),(5986,'E'),(6085,'A'),(6191,'E'),(6050,'C'),(6167,'B')]:
            self.assertTrue(self.out[i]['fields'][f]['flags'],(i,f))
        for i,f in [(6001,'B'),(6002,'B'),(6003,'E')]:
            self.assertFalse(self.out[i]['fields'][f]['flags'],(i,f))
    def test_conflicts(self):
        self.assertIn('source_conflict',self.out[5368]['risks'])
        self.assertIn([5958,'different_content'],self.out[5361]['peers'])
    def test_provenance(self):
        db={q['id']:q for q in read(DIR/'joined.json')}
        for i,o in self.out.items():
            for f,v in o['suggestions'].items():
                self.assertIn(v,[plain(s) for s in o['fields'][f]['reads'].values()])
                t=[db[i]['stem'],*db[i]['choices']][F.index(f)]
                self.assertEqual(plain(t).replace(' ',''),v.replace(' ',''))
    def test_final_ids(self):
        used=set(read(DIR/'extended_gold.json'))
        for label in ('blind','fresh','more','external'):used.update(read(OUT/(label+'_gold.json')))
        held=read(OUT/'final_gold.json')
        self.assertFalse(used.intersection(held))
        self.assertEqual(len(held),48)
        self.assertEqual(sha(ROOT/'engine142.py'),read(OUT/'stats.json')['code'])
    def test_replay(self):
        prior=read(OUT/'metrics.json')
        self.assertEqual(prior,evaluate())
if __name__=='__main__':unittest.main()
