import json
import tempfile
import unittest
from pathlib import Path

import pymupdf
from engine7 import scan, usable, contiguous, parse_native, candidates

class Engine7Tests(unittest.TestCase):
    def test_real_pdf_layers(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"fixture.pdf"
            doc=pymupdf.open()
            page=doc.new_page()
            text="This is a synthetic test paragraph with many words. The text layer must be read directly by every available reader without image recognition."
            page.insert_textbox(pymupdf.Rect(30,30,560,300),text,fontsize=12)
            pix=page.get_pixmap()
            raster=doc.new_page()
            raster.insert_image(raster.rect,pixmap=pix)
            doc.save(path)
            doc.close()
            layers,profile=scan(path)
            self.assertEqual(profile["pages"],2)
            self.assertEqual(profile["native_none"],1)
            self.assertEqual(profile["native_multiple"],1)
            for engine in layers:
                self.assertIn(1,layers[engine])
                self.assertNotIn(2,layers[engine])

    def test_contiguous_and_noise(self):
        self.assertEqual(list(contiguous([1,2,5,7,8])),[[1,2],[5],[7,8]])
        self.assertFalse(usable("abc"))
        self.assertFalse(usable(("synthetic text with sufficient words "*20)+"\ufffd"))

    def test_parser_printed_answer(self):
        text="2020 KPSS\n1. Bu örnekte hangi seçenek doğrudur?\nA) Bir B) İki C) Üç D) Dört E) Beş\n"
        self.assertFalse(parse_native({8:text},"Ders","Konu"))
        rows=parse_native({8:text+"Cevap C'dir."},"Ders","Konu")
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["correct"],2)
        self.assertEqual(rows[0]["explanation"],"")
        self.assertTrue(rows[0]["answer_only"])
        data=candidates("anayasa",{"pymupdf":{8:text+"Cevap C'dir."}})
        self.assertEqual(len(data["pymupdf"][(8,1)]),1)

if __name__=="__main__":
    unittest.main()
