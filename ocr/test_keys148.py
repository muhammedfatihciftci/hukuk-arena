import unittest
from unittest.mock import patch
from audit148 import *

class Audit(unittest.TestCase):
    def setUp(self):
        self.q=dict(id=1,choices=list("abcde"),correct=0)
        self.r=dict(id=1,selected="A",book="A",hits=[["A"]],publish=True)
        self.a=dict(id=1,binding=digest([self.q,self.r]),visual="A",supported=True,url="url",article="1",note="")
    def test_hold(self):
        self.assertFalse(evaluate(self.q,self.r,self.a)['publish'])
    def test_no_law(self):
        self.assertEqual(evaluate(self.q,self.r,None)['legal_check'],'unchecked')
    def test_edited(self):
        with self.assertRaises(ValueError):evaluate(dict(self.q,stem='edited'),self.r,self.a)
    def test_visual(self):
        self.assertEqual(evaluate(self.q,self.r,dict(self.a,visual="B"))['key_check'],'conflict')
    def test_no_hit(self):
        self.assertEqual(classify(dict(self.r,hits=[])),'unresolved')
    def test_repeat(self):
        self.assertEqual(classify(dict(self.r,hits=[['A'],['A']])),'repeated')
    def test_conflict(self):
        self.assertEqual(classify(dict(self.r,hits=[['A'],['B']])),'conflict')
    def test_duplicate(self):
        with self.assertRaises(ValueError):index([self.q,self.q])
    def test_boundary(self):
        with patch('keys148.lines',return_value=[(1,s,0,1)for s in ['1. test','Cevap Adır.','2. test','Cevap B']]):
            self.assertEqual(locate('x',1,1,1),([['A',1,'Cevap Adır.',0,1]],'single'))
    def test_missing_page(self):
        with patch('keys148.lines',return_value=[]):
            self.assertEqual(locate('x',1,1,2)[1],'missing_page')
if __name__=='__main__':unittest.main()
