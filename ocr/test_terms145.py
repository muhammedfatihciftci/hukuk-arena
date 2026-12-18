from terms145 import *
import unittest
class Terminology(unittest.TestCase):
    def test_changes(self):
        for key,a,b in [
            ('polarity','Bu karar geçerlidir.','Bu karar geçerli değildir.'),
            ('polarity','Olabilir','Olamaz'),('polarity','Doğrudur','Yanlıştır'),
            ('scope','En fazla iki ay','En az iki ay'),('scope','Yalnızca hâkim','Hâkim'),
            ('duration','Otuz iş günü','Otuz gün'),('date','01.10.2020','01.11.2020'),
            ('law','4857 sayılı Kanun','4851 sayılı Kanun'),('law','Madde 10','Madde 11'),
            ('number','200 TL','20 TL'),('ratio','%50','%60'),('ratio','1/3','2/3'),
            ('roman','II ve IV','II ve III'),('party',"A, B'ye borçlu","B, A'ya borçlu"),
            ('party','X AŞ','Y AŞ'),('concept','İstinaf','Temyiz'),('concept','Alacaklı','Borçlu')]:
            with self.subTest(key=key,a=a):
                self.assertIn(key,inspect(a,'stem',{'crop':b})['types'])
    def test_clean(self):
        for t in ['Yalnız II','I ve III','Aile birliği','İş Kanunu','En az 15 gün','A ve B','%10','Lex fori']:
            self.assertFalse(inspect(t,'A',{'scan':t})['alert'],t)
        self.assertFalse(extract('Bir ayakkabı')['duration'])
        self.assertFalse(inspect('Ödeme','E',{'scan':'Ödeme Çözüm: Borçlu 3 gün'})['alert'])
    def test_markers(self):
        for t in ['Haksızrekabet','9o 60','I5gün','1 veli','Medlis','Enaz 10','Lexcausae','4857sayılı']:
            self.assertTrue(anomalies(t,'B'),t)
    @unittest.skipUnless((TARGET/'drafts.json').exists(),'private data')
    def test_records(self):
        rows=read(TARGET/'review.json')
        self.assertEqual(len(rows),1014)
        self.assertEqual(sum(len(o['fields'])for o in rows),6084)
        self.assertFalse(any(a['publish']for a in rows+read(TARGET/'drafts.json')))
        self.assertTrue(any(o['id']==5368 and 'answer_check'in o['issues']for o in rows))
        self.assertTrue(all(o['stage']!='adapted'for o in read(TARGET/'drafts.json')))
    @unittest.skipUnless((TARGET/'visual.json').exists(),'private data')
    def test_visual(self):
        rows=read(TARGET/'prioritized.json')
        self.assertTrue(any(o['id']==5477 and o['state']=='different'for o in rows))
        self.assertTrue(all(o['state'] not in ('marker','disagreement')for o in rows if o['stage']=='ready'))
        self.assertEqual(len(rows),read(TARGET/'summary.json')['counts']['alert_fields'])
if __name__=='__main__':unittest.main()
