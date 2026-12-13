import unittest
from PIL import Image
from region73 import anchors,crop_regions,candidate,tsv_lines

class RegionTests(unittest.TestCase):
    def test_printed_boundaries(self):
        lines=[(10,20,"2020 KPSS"),(30,40,"12. Bir örnek soru"),
               (45,55,"A) Bir"),(70,80,"Çözüm: Açıklama"),
               (95,105,"2021 KPSS"),(115,125,"13. Yeni soru")]
        starts=anchors(lines)
        self.assertEqual([a[2] for a in starts],[12,13])
        im=Image.new("L",(400,500),255)
        self.assertFalse(crop_regions(8,11,im,starts))
        regions=crop_regions(8,12,im,starts)
        self.assertEqual(regions[0][1],(0,0,400,90))
        self.assertFalse(regions[0][3])
        self.assertTrue(crop_regions(8,13,im,starts)[0][3])
        self.assertFalse(crop_regions(8,12,im,starts+[(250,260,12)]))
    def test_requires_source_answer(self):
        ref={"source_page":8,"number":12}
        text="2020 KPSS\n12. Bu örnekte hangi seçenek doğrudur?\nA) Bir B) İki C) Üç D) Dört E) Beş\n"
        self.assertIsNone(candidate({8:text},ref,"anayasa","Ders","Konu"))
        q=candidate({8:text+"Cevap C'dir."},ref,"anayasa","Ders","Konu")
        self.assertEqual(q["correct"],2)
        self.assertIsNone(candidate({8:text+"Cevap C'dir."},{"source_page":8,"number":13},"anayasa","Ders","Konu"))
        self.assertIsNone(candidate({8:text.replace("C) Üç ","")+"Cevap C'dir."},ref,"anayasa","Ders","Konu"))

if __name__=="__main__":
    unittest.main()
