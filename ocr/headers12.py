from rules12 import *
import headers11,tesserocr
class Repeat:
    def __init__(self):self.api=tesserocr.PyTessBaseAPI(path='fast',lang='tur',psm=7,oem=1)
    def SetPageSegMode(self,m):self.api.SetPageSegMode(m)
    def SetImage(self,im):
        self.api.SetImage(enhance(im.resize((int(im.width*1.48),int(im.height*1.48)),Image.Resampling.LANCZOS),1))
    def GetUTF8Text(self):return self.api.GetUTF8Text()
    def MeanTextConf(self):return self.api.MeanTextConf()
def headkey(v):
 return v['year'],re.sub(r'[\s().,–—-]+','',tr(v['title']))
def match(a,b):
 return bool(a and b and headkey(a)==headkey(b) and max(a['confidence'],b['confidence'])>=80 and min(a['confidence'],b['confidence'])>=52 and not re.search(r'(?i)orijinai|orjinal|[!?*<>]',a['title']))
def run(k):
 dest=Path('head12');dest.mkdir(exist_ok=True)
 headers11.docs2[k]=doc(k);api=Repeat();total=ok=0
 for x in records(k):
    if x['audit']['status']!='metadata':continue
    p=x['page'];n=x['number'];total+=1
    f=Path('headers11')/k/f'{p}.json';g=dest/(uid(k,x)+'.json')
    if not g.exists():
        a=get(f).get(str(n)) if f.exists() else None
        b=headers11.candidates(k,page(k,p),{n},api).get(str(n))
        tmp=g.with_suffix('.tmp');tmp.write_text(json.dumps(dict(first=a,second=b,matched=match(a,b)),ensure_ascii=False),encoding='utf8');tmp.replace(g)
    ok+=int(get(g)['matched'])
 api.api.End()
 print(k,total,ok,flush=True);return total
if __name__=='__main__':
 from concurrent.futures import ProcessPoolExecutor
 a=dict(year=2022,title='KPSS',confidence=92)
 assert match(a,a) and not match(a,dict(a,year=2019)) and not match(a,dict(a,title='SMMM'))
 with ProcessPoolExecutor(2) as ex:assert sum(ex.map(run,BOOKS))==183
