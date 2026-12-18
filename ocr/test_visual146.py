import unittest
from compare146 import *
class Visual(unittest.TestCase):
    def test_letters(self):
        self.assertEqual(separate(['A) I B) II C) III D) IV E) V'],'C',3),('III',None))
        for text in ['B) 4 D) 6','C) 4 C) 2','O) 5','C) 3 Çözüm: 7','A) 1 B) 2']:
            self.assertIsNone(separate([text],'C',3)[0])
    def test_stem(self):
        self.assertEqual(separate(['23. Aşağıdaki hü-','kümler'],'stem',23)[0],'Aşağıdaki hükümler')
        self.assertIsNone(separate(['24. Başka soru'],'stem',23)[0])
    def test_unknown(self):
        self.assertEqual(classify({'lines':[]},'A',1,'A')[0],'unlocated')
        self.assertEqual(classify({'lines':[{'raw':'B) 20'}]},'B',1,'20')[0],'no_score_same')
    def test_critical(self):
        self.assertEqual(classify({'lines':[{'raw':'B) 20 gün','confidence':.99}]},'B',1,'2 gün')[0],'critical')
    @unittest.skipUnless((BASE/'summary.json').exists(),'private evidence')
    def test_inventory(self):
        rows=read(BASE/'context.json')
        self.assertEqual(len(rows),713)
        self.assertEqual(sum(read(BASE/'summary.json')['counts'].values()),len(rows))
        self.assertTrue(all(not a['publish']for a in rows+read(BASE/'differences.json')))
        self.assertEqual(len(rows),len(read(BASE/'observations.json'))+len(read(TARGET/'visual.json'))+len(read(BASE/'remaining.json')))
        self.assertEqual((BASE/'inceleme.html').read_text(encoding='utf8').count('<article>'),len(rows))
    @unittest.skipUnless((BASE/'summary.json').exists(),'private evidence')
    def test_source(self):
        for a in read(BASE/'index.json'):
            for z in a['lines']:
                self.assertEqual(sha(CACHE/z['file']),z['sha'])
        for a in read(BASE/'context.json'):
            if a['result']=='unlocated':self.assertTrue((CACHE/a['context']).is_file())
if __name__=='__main__':unittest.main()
