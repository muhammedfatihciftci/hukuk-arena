import unittest
from engine13 import *
from PIL import ImageDraw

class Safety(unittest.TestCase):
    def setUp(self):
        self.row=dict(stem='Aşağıdakilerden hangisi doğrudur?',choices=list('ABCDE'),exam_name='KPSS',exam_year=2018,source_page=8,question_type='exam',correct=0,category='İş Hukuku')
        self.group={k:dict(key=['A'],order='ABCDE') for k in ('scan','layer')}
    def test_01_gutter(self):
        im=Image.new('L',(100,40),255)
        ImageDraw.Draw(im).rectangle((10,9,64,21),fill=0)
        self.assertGreaterEqual(line_crop(im,(8,6,50,25)).width,62)
        self.assertLessEqual(line_crop(im,(8,6,50,25),(0,55)).width,52)
    def test_02_join(self):
        self.assertEqual(join_lines(['ser-','maye'],TERMS),'sermaye')
        self.assertEqual(join_lines(['5-','10'],TERMS),'5- 10')
    def test_03_terms(self):
        self.assertEqual(joins('Ücretödeme',TERMS),['ücret ödeme'])
        self.assertFalse(joins('meclisine',{'meclisi','ne'}))
    def test_04_neighbor(self):
        self.assertEqual(isolate('B) 4 C) 3','B',1),'4')
        self.assertFalse(isolate('B) 4 B) 3','B',1))
        self.assertEqual(option_boxes([[5,6,12,10,1,'A)'],[19,6,19,10,1,'abc'],[40,6,10,10,1,'B)']],'A'),[5,6,38,16])
    def test_05_recognition(self):
        a=[['evet',.9],['evet',.96]]
        self.assertIn('field_check',compare('evet',{},a,TERMS)[0])
        self.assertFalse(compare('evet',{'scan':'evet'},a,TERMS)[0])
    def test_06_year(self):
        h={'a':(2018,'KPSS'),'b':(2019,'KPSS')}
        self.assertEqual(title_check(self.row,h)[1],'year_conflict')
        h['b']=h['a']
        self.assertEqual(title_check(self.row,h)[0],h['a'])
    def test_07_protected(self):
        for a,b in [('30 gün','3 gün'),('olamaz','olabilir'),('II','III'),('%20','20')]:
            self.assertIn('critical_check',compare(a,{'scan':b},[],TERMS)[0])
    def test_08_proof(self):
        issues=set()
        image_check('missing',{'page':4},self.row,{'stem':{'image':'bad'}},issues,{})
        self.assertIn('image_mismatch',issues)
    def test_09_law(self):
        day=datetime.date(2026,12,17)
        t='Madde 1 - test'
        doc={'1:1':dict(text=t,date=day.isoformat(),url='https://www.mevzuat.gov.tr/MevzuatMetin/1.5.1.pdf')}
        proof=dict(hash=legal_hash(self.row),answer=0,unique=True,original=True,reason='sample',at_exam=2018,date=day.isoformat(),articles=[dict(law=1,article=1,digest=digest(t))])
        self.assertFalse(law_check(self.row,proof,doc,day))
        self.assertEqual(law_check(self.row,proof,doc,day+datetime.timedelta(days=90)),'stale')
        doc['1:1']['text']+=' modified'
        self.assertEqual(law_check(self.row,proof,doc,day),'law_changed')
        self.assertEqual(law_check(dict(self.row,correct=1),proof,doc,day),'changed')
    def test_10_gate(self):
        self.assertFalse(game(self.row,self.group))
        self.assertIn('excluded',game(dict(self.row,question_type='true_false'),self.group))
        self.assertIn('adapted',game(dict(self.row,exam_name='KPSS güncellenmiş'),self.group))
        self.assertIn('choices',game(dict(self.row,choices=list('AABCD')),self.group))
        self.group['scan']['key']=['B']
        self.assertIn('key_check',game(self.row,self.group))

if __name__=='__main__':unittest.main()

