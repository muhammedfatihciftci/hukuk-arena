from law84 import *
import unittest
class Evidence(unittest.TestCase):
    def setUp(self):
        self.idx=Index()
        self.idx.add('5237','sig',['MADDE 7 – Bu düzenleme bakımından yetkili olan tek kurum örnek denetim kuruludur.\nMADDE 8 - (Mülga: 5/1/2023)\nGeçici madde 7 - Örnek'])
        self.q=dict(id=1,fp='fp',explanation_fp='s',stem='5237 sayılı Kanun madde 7 kapsamında hangisi geçerlidir?',choices=['yetkili olan tek kurum örnek denetim kuruludur','B','C','D','E'],correct=0,exam_year=2020,explanation='Bu düzenleme bakımından yetkili olan tek kurum örnek denetim kuruludur.')
    def test_citation(self):
        r=self.idx.match(self.q)
        self.assertEqual(r['refs'][0]['num'],'7')
        self.assertTrue(r['refs'][0]['choice'])
        self.assertNotIn('verified',r)
    def test_negative(self):
        self.assertIn('negative',self.idx.match(dict(self.q,stem=self.q['stem']+' değildir'))['flags'])
    def test_missing(self):
        self.assertEqual(self.idx.match(dict(self.q,stem='9999 sayılı Kanun',explanation=''))['state'],'missing_law')
    def test_repeal(self):
        self.assertIn('repeal',self.idx.match(dict(self.q,stem='5237 sayılı Kanun madde 8',explanation=''))['flags'])
    def test_time(self):
        self.assertIn('quantity_missing',self.idx.match(dict(self.q,correct=1,choices=['A','15 gün','C','D','E']))['flags'])
    def test_special(self):
        self.assertFalse(self.idx.match(dict(self.q,stem='5237 sayılı Kanun geçici madde 7',explanation=''))['refs'])
if __name__=='__main__':unittest.main()
