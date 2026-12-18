import unittest,io
from reportlab.pdfgen.canvas import Canvas
from belgex9 import parse,read,pdfium
book={'category':'Test','chapters':[[1,'Konu']]}
base="2020 KPSS\n1. Bu örnekte hangisi seçilmelidir?\nA) Bir B) İki C) Üç D) Dört E) Beş\nÇözüm: "
def attempt(text):
    pages=dict(enumerate(text.split('~'),1))
    return parse(pages,{i:dict(grid=False,flags=[]) for i in pages},book,'test')
class Test(unittest.TestCase):
    def test_columns(self):
        b=io.BytesIO();c=Canvas(b,pagesize=(600,800))
        for i in range(35):
            for x,t in [(32,'Left'),(325,'Right')]:
                c.drawString(x,735-i*19,t+' sample text with question and choices')
        c.save()
        with pdfium.PdfDocument(b.getvalue()) as d:
            s,m=read(d[0],None)
        self.assertEqual(len(m['cuts']),1)
        self.assertEqual(m['method'],'text')
        self.assertLess(s.rindex('Left'),s.index('Right'))
    def test_page_break(self):
        d,r=attempt(base+"Örnek ~açıklama. Cevap C'dir.")
        self.assertEqual(d[0]['row']['correct'],2)
        self.assertEqual(d[0]['end_page'],2)
        self.assertEqual(d[0]['prose_candidate'],'Örnek açıklama.')
    def test_grid(self):
        d,_=attempt(base+"Yıl | Sayı | Ay\nCevap A'dır.")
        self.assertNotIn('prose_candidate',d[0])
        self.assertEqual(d[0]['row']['explanation'],'')
    def test_key(self):
        d,r=attempt(base+"açıklama.\n"+base.replace('1. Bu','2. Başka bir')+"test. Cevap B'dir.")
        self.assertEqual([x['number'] for x in d],[2])
        self.assertIn('answer',r[0]['reasons'])
    def test_ambiguous(self):
        self.assertFalse(attempt(base+"Cevap B'dir. Cevap D'dir.")[0])
    def test_lost_choice(self):
        self.assertFalse(attempt(base.replace('C)','')+"Cevap B'dir.")[0])
if __name__=='__main__':unittest.main()
