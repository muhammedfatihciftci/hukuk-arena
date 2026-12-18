from local146 import *
from PIL import ImageDraw
def build():
    rows=read(BASE/'comparison.json')
    groups={}
    for a in rows:
        if a['result']=='unlocated':groups.setdefault(a['uid'],[]).append(a)
    for uid,items in groups.items():
        if not uid:continue
        k,p,n=uid.split('-');im,s,l,t,h=page(k,int(p))
        img=im.copy();img.thumbnail((830,1600));img.save(CACHE/(uid+'.png'))
        for a in items:
            a['context']=uid+'.png';a['page_sha']=h
    save(BASE/'context.json',rows)
    print(len(groups))
if __name__=='__main__':build()