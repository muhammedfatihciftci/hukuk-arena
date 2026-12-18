import unittest
from router142 import *
class Routing(unittest.TestCase):
    def test_pdf(self):
        from reportlab.pdfgen import canvas as generator
        from reportlab.lib.utils import ImageReader
        from PIL import Image
        import io
        b=io.BytesIO()
        c=generator.Canvas(b)
        for text,picture in [('A full line of readable direct text plus a few more words for this test page.',False),('',True),('Header',True),('',False)]:
            if text:c.drawString(10,550,text)
            if picture:c.drawImage(ImageReader(Image.new('L',(100,120),193)),20,20)
            c.showPage()
        c.save()
        doc=pdf.PdfDocument(b.getvalue())
        for i,expected in enumerate(['text','ocr','mixed','inspect']):
            p=doc[i];tp=p.get_textpage()
            n=tp.count_chars()
            self.assertEqual(route(tp.get_text_bounded() if n else '',n,len(list(p.get_objects(filter=[pdf.raw.FPDF_PAGEOBJ_IMAGE])))),expected)
            tp.close();p.close()
        doc.close()
    def test_gaps(self):
        self.assertEqual(gaps(np.array([[255,0,255,255,0,255]])),[(2,2)])
        self.assertEqual(gaps(np.ones((10,12))*255),[])
    def test_noise(self):
        self.assertFalse(reasons('Ödeme',['Ödeme i','Ödeme ;']))
        self.assertIn('word_gap',reasons('herbiri',['her biri']))
    def test_damage(self):
        self.assertEqual(route('kelime '*20+'\ufffd',142,1),'check_layer')
    @unittest.skipUnless((DEST/'results.json').exists(),'private data')
    def test_source(self):
        r=read(DEST/'results.json')
        self.assertEqual(r['router'],{'inspect':2,'ocr':1401})
        for g in ['final_gold','unseen_gold']:
            self.assertEqual(r[g]['matrix'],[15,0,0,33])
        self.assertTrue(all(not a['publish'] for a in read(DEST/'review.json')))
if __name__=='__main__':unittest.main()
