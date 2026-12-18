import unittest
from reconcile10 import parse,combine,field_scores
base="2020 KPSS\n1. Bu örnek için seçeneklerden hangisi doğrudur?\nA) Bir B) İki C) Üç D) Dört E) Beş\n"
book={'category':'Test','chapters':[[1,'A']],'file':'test.pdf'}
def sample(text):
    return parse(dict(enumerate(text.split('~'),1)),{},book,'scan')[0]
class Test(unittest.TestCase):
    def test_direct(self):
        self.assertEqual(sample(base+"Cevap A'dır.")[(1,1)]['row']['correct'],0)
    def test_solution_table(self):
        rec=sample(base+"Çözüm: tablo 1~Cevap B'dir.")[(1,1)]
        self.assertTrue(rec['table']);self.assertNotIn('prose',rec)
        self.assertEqual(rec['row']['explanation'],'')
    def test_missing(self):
        self.assertNotIn('row',sample(base.replace('C)','')+"Çözüm: Cevap A'dır.")[(1,1)])
    def test_conflict(self):
        a,b=[sample(base+"Çözüm: Cevap "+x+"'dir.") for x in 'BC']
        rec=combine(a,b,{1:{}})[0];self.assertNotIn('row',rec)
        self.assertEqual(rec['errors'],['key_conflict'])
    def test_score(self):
        x=field_scores(dict(stem='test',choices=['A','X','C','D','E']),{'boxes':[[0,0,10,10,93,'test']]})
        self.assertEqual(x,[93,None,None,None,None,None])
    def test_detached(self):
        a=sample(base.replace('1. ','1.\n')+"Çözüm: Cevap E'dir.")
        self.assertEqual(a[(1,1)]['row']['correct'],4)
if __name__=='__main__':unittest.main()
