import unittest
from engine8 import *

class Test8(unittest.TestCase):
    def setUp(self):
        self.ref=dict(book='anayasa',number=1,source_page=5)
        self.text="2020 KPSS\n1. Bu soruda hangi seçenek doğrudur?\nA) Bir B) İki C) Üç D) Dört E) Beş\n"
    def read(self,v):
        return parse(v,self.ref,'anayasa','Ders','Konu')
    def test_standalone(self):
        q,r=self.read({5:self.text+"Cevap C'dir."})
        self.assertEqual(r,'candidate')
        self.assertEqual(q['correct'],2)
        self.assertEqual(q['explanation'],'')
    def test_missing(self):
        for t in (self.text,self.text+"Cevap C'dir.\nCevap A'dır.",self.text.replace('C)','B)')+"Cevap D'dir.",self.text.replace('1.','2.')+"Cevap D'dir.",self.text+"Çözüm: Bu soru iptal edilmiştir. Cevap D'dir."):
            self.assertIsNone(self.read({5:t})[0])
    def test_two_pages(self):
        q,r=self.read({5:self.text.replace(' B)','\nB)')+'Çözüm: Bu örnek için cevap açık.',6:"Cevap B'dir."})
        self.assertEqual(q['correct'],1)
    def test_fallback(self):
        ref=dict(self.ref,source_page=24,stem="Bu soruda hangi seçenek doğrudur?",choices=["Bir","İki","Üç","Dört","Beş"],correct=2,exam_year=2020,exam_name="KPSS")
        data=dict(reason='no_anchor',readings={})
        result=fallback(data,dict(reference=ref),'anayasa',lambda p:self.text+"Cevap C'dir." if p==24 else "")
        self.assertEqual(result['readings']['visual']['correct'],2)
        self.assertEqual(fallback(dict(reason='invalid'),{},'anayasa',None)['reason'],'invalid')
    def test_terms(self):
        a=dict(stem='I. Bu kural en az 14 gün uygulanmaz.',choices=list('ABCDE'))
        for token,replacement in [('I.','II.'),('14','15'),('gün','yıl'),('az','çok'),('uygulanmaz','uygulanır'),('.',',')]:
            self.assertIn('critical_0',compare(a,dict(a,stem=a['stem'].replace(token,replacement))))
        self.assertFalse(compare(a,dict(a,stem=unicodedata.normalize('NFD',a['stem'].replace(' ','  ')))))
        self.assertTrue(suspect('Mezlisi'))
        self.assertIn('choices',compare(a,dict(a,choices=list('ABCDF'))))

if __name__=='__main__':unittest.main()
