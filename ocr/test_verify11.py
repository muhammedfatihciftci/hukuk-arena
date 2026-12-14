import unittest
from verify11 import *
from copy import deepcopy
body="""2024 KPSS
7. Örnek soruda işlem süresi kaç gündür?
A) 1 gün B) 2 gün C) 3 gün D) 4 gün E) 5 gün
Çözüm: Örnek. Cevap B'dir.
2023 KPSS
8. Diğer bir soru hangisidir?
A) a B) b C) c D) d E) e
Çözüm: İkinci. Cevap C'dir."""
def sample():
 return dict(number=7,errors=[],flags=['single_read','header_from_layer'],answer='B',row=dict(stem='Örnek soruda işlem süresi kaç gündür?',choices=[str(i)+' gün' for i in range(1,6)],correct=1,exam_name='KPSS',exam_year=2024,active=False,category='Örnek',topic='Test',source_page=1,explanation=''))
def check(t=body,x=None):
 return audit(x or sample(),dict(scan=parts(body,7,8),crop=parts(t,7,8)))
class Verify(unittest.TestCase):
 def test_pass(self):self.assertEqual(check()['status'],'candidate')
 def test_conflict(self):self.assertIn('key_conflict',check(body.replace('B’','D’').replace("B'","D'"))['issues'])
 def test_false_key(self):self.assertIn('key_check',check(body.replace("Cevap B'dir.",''))['issues'])
 def test_bonus(self):self.assertIn('key_check',check(body.replace("Cevap B'dir.","\nŞU DA SORULABİLİR\nCevap B'dir."))['issues'])
 def test_year(self):self.assertIn('year_conflict',check(body.replace('2024','2014'))['issues'])
 def test_amount(self):self.assertIn('number_check',check(body.replace('3 gün','30 gün'))['issues'])
 def test_order(self):self.assertNotEqual(check(body.replace('C)','D)'))['status'],'candidate')
 def test_marker(self):self.assertEqual(check(body.replace('C)','©)'))['status'],'candidate')
 def test_glued(self):self.assertIn('field_check',check(body.replace('işlem süresi','işlemsüresi'))['issues'])
 def test_table(self):
    x=sample();x['table']=True;x['row']['explanation']='tablo';check(x=x);self.assertFalse(x['row']['explanation'])
 def test_roman(self):
    r=sample()['row'];r['stem']='I. İlk önerme III. Son önerme hangisi?';self.assertIn('roman',guard(r))
 def test_dup(self):
    a=sample();a['audit']=check();b=deepcopy(a);b['row']['choices'].reverse();duplicates([a,b]);self.assertIn('duplicate',b['audit']['issues'])
 def test_no_single(self):self.assertNotEqual(audit(sample(),dict(scan=parts(body,7,8)))['status'],'candidate')
 def test_invalid(self):self.assertIn('invalid',check(body.replace('Örnek.','Soru iptal edildi.'))['issues'])
 def test_header(self):
    x=sample();x['row'].update(exam_name='',exam_year=None)
    self.assertEqual(check(x=x)['changed'],['exam'])
 def test_multi(self):self.assertIn('multiple_solutions',check(body.replace('Örnek.',"Cevap B'dir."))['issues'])


class Regression(unittest.TestCase):
 def test_separate_solution(self):
    t=body.replace('Çözüm: Örnek.', '\n\f\nBaşka bir dilde 12 gün.')
    self.assertEqual(check(t)['status'],'candidate')
 def test_weak_marker(self):
    t=body.replace('C)','O ')
    self.assertEqual(check(t)['status'],'candidate')
    self.assertNotEqual(audit(sample(),dict(scan=parts(t,7,8),crop=parts(t,7,8)))['status'],'candidate')
 def test_ambiguous_header(self):
    x=sample();x['row'].update(exam_name='',exam_year=None)
    self.assertIn('exam',check(body.replace('KPSS','SMMM'),x)['issues'])
 def test_exact_number(self):
    self.assertIsNone(parts(body,5,6))
 def test_critical(self):
    x=sample();x['row']['stem']='Hangisi doğru değildir?'
    v=parts(body,7,8);v['fields']['stem']=x['row']['stem']
    w=deepcopy(v);w['fields']['stem']='Hangisi doğrudur?'
    self.assertIn('critical_check',audit(x,dict(scan=v,crop=v,layer=w))['issues'])

if __name__=='__main__':unittest.main()
