import unittest
from layout143 import *
class Geometry(unittest.TestCase):
    def test_mixed_columns(self):
        lines=[line([[0,0,400,12,99,'Heading']],1)]
        for y in range(6):
            lines.append(line([[0,20*y+20,155,12,99,'L'+str(y)],[230,20*y+20,150,12,99,'R'+str(y)]],1))
        result,edges=order(lines)
        self.assertTrue(edges)
        self.assertEqual([z[4] for z in result],['Heading']+[k+str(i) for k in 'LR' for i in range(6)])
    def test_single_inline(self):
        row=line([[n*80,0,45,12,99,f+')1'] for n,f in enumerate('ABCDE')],1)
        self.assertEqual(order([row])[1],[])
        self.assertEqual([z[4]for z in pieces(row)],['A)1','B)1','C)1','D)1','E)1'])
    def test_break(self):
        d,err=parse(['A) İlk','şıkkın devamı','B) İki C) Üç', "D) Dört 'E) Beş"])
        self.assertIsNone(err);self.assertEqual(d['A'],'İlk şıkkın devamı')
        self.assertEqual(d['D'],'Dört')
    def test_fail_closed(self):
        for row in ['A) t B) x D) y E) z','A) a B) b C) c D) d E) e Cevap: D','B) b A) a C) c D) d E) e','A) a B) b B) c D) d E) e','A) a B) b C) c D) d E)']:
            self.assertFalse(parse([row])[0])
    @unittest.skipUnless((OUT/'layout.json').exists(),'private data')
    def test_all(self):
        r=read(OUT/'layout.json')
        self.assertEqual(len(r),1014)
        for o in r:
            self.assertFalse(o['publish'])
            if o.get('fields'):
                self.assertEqual(list(o['fields']),list('ABCDE'))
                self.assertTrue(all(o['fields'].values()))
                self.assertTrue(o['proof'])
                self.assertEqual(sorted(p['p'] for p in o['proof']),[p['p'] for p in o['proof']])
    def test_book_pair(self):
        a=layout('anayasa',235);b=layout('is',127)
        if not a or not b:self.skipTest('private data')
        shifted=[line([[w[0]+1600,*w[1:]] for w in z[5]],z[6])for z in b]
        result,edges=order(a+shifted)
        self.assertTrue(edges)
        self.assertEqual(result,sorted(a,key=lambda z:(z[1],z[0]))+sorted(shifted,key=lambda z:(z[1],z[0])))
    @unittest.skipUnless((OUT/'drafts.json').exists(),'private data')
    def test_proof(self):
        rows={o['id']:o for o in read(OUT/'layout.json')}
        self.assertEqual(rows[6104]['fields']['C'],'22')
        self.assertEqual(rows[5468]['fields']['D'],'Vergi daireleri')
        self.assertEqual(rows[6298]['fields']['B'],'15 gün')
        self.assertFalse(rows[6290]['fields'])
        self.assertEqual(rows[5368]['status'],'unmatched')
        for i,g in read(OUT/'visual.json').items():
            self.assertEqual(rows[int(i)]['fields']['E'],g['E'])
        changes=read(OUT/'drafts.json')
        self.assertFalse(any(o['publish']for o in changes))
        self.assertTrue(any(o['id']==6193 and 'adapted_exclude' in o['review'] for o in changes))
    @unittest.skipUnless((DEST/'comparison.json').exists(),'private data')
    def test_holdout(self):
        r=read(DEST/'comparison.json')
        self.assertEqual(r['code'],read(DEST/'hold.json')['code'])
        a=r['groups']['hold_gold']
        self.assertGreater(a['current']['matrix'][0],a['wide']['matrix'][0])
        self.assertLess(a['current']['matrix'][1],a['wide']['matrix'][1])
if __name__=='__main__':unittest.main()
