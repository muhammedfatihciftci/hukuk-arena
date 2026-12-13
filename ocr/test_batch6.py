from batch6 import selection, groups, compare, parse_batch
import unittest

class BatchTests(unittest.TestCase):
    def test_ranges(self):
        info = dict(pages=8,chapters=[[1,'A'],[5,None],[7,'B']],category='C')
        self.assertEqual([g[0] for g in groups(info,selection('1-2,4-8',8))],[[1,2],[4],[7,8]])
        for s in ('0','9','2-1'):
            with self.assertRaises(ValueError):
                selection(s,8)

    def test_comparison(self):
        q = dict(book='b',source_page=4,number=1,choices=['X'])
        r = dict(q)
        compare([r],[dict(q,choices=['Y'])])
        self.assertEqual(r['differences'],['choices'])
        compare([r],[q,q])
        self.assertEqual(r['comparison'],'ambiguous')

    def test_key_only(self):
        s = "2020 KPSS\n1. Bu örnekte hangi seçenek doğrudur?\nA) Bir B) İki C) Üç D) Dört E) Beş\n"
        self.assertFalse(parse_batch({1:s},'Ders','Konu')[0])
        rows,_ = parse_batch({1:s+"Cevap C'dir."},'Ders','Konu')
        self.assertEqual((rows[0]['correct'],rows[0]['explanation']),(2,''))

if __name__=='__main__':
    unittest.main()
