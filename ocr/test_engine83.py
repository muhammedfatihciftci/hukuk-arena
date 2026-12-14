import unittest
from engine83 import assess

class Replay(unittest.TestCase):
    def setUp(self):
        self.loc=dict(book='anayasa',page=24,number=1)
        self.body="2020 KPSS\n1. Bu örnekte hangi seçenek doğrudur?\nA) Bir B) İki C) Üç D) Dört E) Beş\n"
        self.key="Cevap C'dir."
    def read(self,t):
        return assess(self.loc,lambda p,m:t if p==24 else '')
    def test_match(self):
        a=self.read(self.body+self.key)
        self.assertEqual(a['candidate']['correct'],2)
        self.assertEqual(a['matching_passes'],2)
    def test_unsafe(self):
        for t in [self.body,self.body+self.key+'\n'+self.key,self.body.replace('C)','A)')+self.key,
                  self.body.replace('1.','7.')+self.key,self.body+'Çözüm: Bu soru iptal edilmiştir. '+self.key,
                  (self.body+self.key+'\n')*2]:
            self.assertNotIn('candidate',self.read(t))
    def test_split(self):
        a=assess(self.loc,lambda p,m:self.body+"Çözüm: Ayrıntılı çözüm." if p==24 else self.key+'\n2021 KPSS\n2. Sıradaki soru')
        self.assertEqual(a['candidate']['correct'],2)
    def test_disagreement(self):
        a=assess(self.loc,lambda p,m:self.body+(self.key if m==3 else "Cevap D'dir."))
        self.assertEqual(a['status'],'unsafe')
        a=assess(self.loc,lambda p,m:self.body.replace('Bir','Bir' if m==3 else 'İlk')+self.key)
        self.assertEqual(a['status'],'ambiguous')
if __name__=='__main__':unittest.main()
