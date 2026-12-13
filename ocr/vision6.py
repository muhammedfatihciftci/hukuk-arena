"""OCR 6 image reader. Local, private, no network calls."""
import re, unicodedata
import numpy as np
from PIL import Image
import pypdfium2 as pdfium

def angle(im):
    # Maximise horizontal ink projection using the body, not the page edges.
    w,h=im.size
    sample=im.crop((w//9,h//10,w*8//9,h*9//10))
    sample.thumbnail((950,1500))
    def score(a):
        arr=np.asarray(sample.rotate(a,fillcolor=255))<150
        return float(np.var(arr.sum(axis=1)))
    best=max(range(-8,9),key=lambda k:score(k/4))/4
    return max((best+i/20 for i in range(-4,5)),key=score)

def clean_page(image):
    im=image.convert('L')
    a=angle(im)
    if abs(a)>.04:
        im=im.rotate(a,resample=Image.Resampling.BILINEAR,fillcolor=255)
    w,h=im.size
    # Headers in this edition end above 7% of page height.
    ink=np.array(im.crop((int(w*.048),int(h*.07),int(w*.944),int(h*.99))))
    dark=ink<155
    # Erase only uninterrupted rules. Dense type can cover over half a row.
    for view in [ink,ink.T]:
        for r in np.flatnonzero((view<155).mean(axis=1)>.12):
            ends=np.flatnonzero(np.diff(np.r_[False,view[r]<155,False]))
            for x,y in ends.reshape(-1,2):
                if y-x>view.shape[1]*.115:
                    view[max(0,r-1):r+2,x:y]=255
    return Image.fromarray(ink)

def read_page(doc,p,api,force=False):
    page=doc[p-1]
    try:
        layer=page.get_textpage()
        try:
            text=unicodedata.normalize("NFC",layer.get_text_bounded())
        finally:
            layer.close()
        if not force and len(text.strip())>=150 and not re.search(r'[\ufffd\x00]|[\ue000-\uf8ff]',text) and len(re.findall(r'\b[^\W\d_]{3,}\b',text))>=20:
            return text,'native'
        image=page.render(scale=2850/page.get_height(),grayscale=True).to_pil().copy()
        clean=clean_page(image)
        api.SetImage(clean)
        api.SetSourceResolution(300)
        api.Recognize()
        return visual_text(clean,api.GetTSVText(0),api),'tur-best'
    finally:
        page.close()

def spans(mask):
 return np.flatnonzero(np.diff(np.r_[False,mask,False])).reshape(-1,2)
def segments(line):
 return [(a,b) for a,b in spans(line.sum(axis=0)>1) if b-a>=2]
def lanes(line):
 boxes=segments(line)
 if len(boxes)<20:return []
 gaps=np.array([a-b for (_,b),(a,_) in zip(boxes,boxes[1:])])
 if len(gaps)<4 or sorted(gaps)[-4]<line.shape[0]*.65:return []
 return np.split(np.array(boxes),np.sort(np.argsort(gaps)[-4:])+1)

def roman_choice(line,group):
    # Alphabet labels A) through E) have a body and a taller parenthesis.
    shape=[(b-a,(line[:,a:b].sum(axis=1)>0).sum()) for a,b in group]
    if len(shape)<3:return
    h=shape[0][1]
    if h<15 or not (.36*h<shape[0][0]<.95*h and shape[1][1]>=h and .15*h<shape[1][0]<.42*h):return
    s=''
    for w,t in shape[2:]:
        if .86*h<=t<=1.12*h and .065*h<=w<=.23*h:s+='I'
        elif .23*h<t<.5*h and w<.28*h:s+=','
        elif .58*h<t<.86*h and .39*h<w<.79*h:s+='v'
        elif .86*h<=t<=1.12*h and .95*h<w<1.45*h:s+='Y'
        elif .58*h<t<.86*h and w<.24*h:s+='i'
        else:return
    if re.fullmatch(r'YIvivI{1,3}',s):return 'Yalnız '+s[5:]
    if re.fullmatch(r'I{1,3}(,I{1,3})*vvI{1,3}',s):
        tokens=re.split(r',|vv',s)
        if len(tokens)==len(set(tokens)):return s.replace('vv',' ve ').replace(',',', ')
    if re.fullmatch('I{1,3}',s):return s

def roman_lines(image):
    im=np.asarray(image)<140
    result=[]
    for y,z in spans(im.sum(axis=1)>5):
        if not 18<=z-y<=65:continue
        line=im[y:z]
        groups=lanes(line)
        if len(groups)!=5:continue
        choices=[roman_choice(line,g) for g in groups]
        if all(choices) and len(set(choices))==5:
            result.append((int(y),int(z),choices))
    return result

def premise_rows(image):
    im=np.asarray(image)<140
    marks=[]
    for y,z in spans(im.sum(axis=1)>5):
        if not 20<=z-y<=50:continue
        line=im[y:z]
        boxes=segments(line)
        for start in (0,2,3,4):
            if len(boxes)<=start+2:continue
            x=boxes[start][0]
            if start and x-boxes[start-1][1]<30:continue
            i=start
            for a,b in boxes[start:]:
                h=(line[:,a:b].sum(axis=1)>0).sum()
                if 2<=b-a<=6 and 23<=h<=33:
                    i+=1
                    continue
                if 1<=i-start<=3 and 2<=h<=8 and 3<=b-a<=13 and a-boxes[i-1][1]<10 and i+1<len(boxes):
                    marks.append((int(y),int(z),int(x),int(b),'I'*(i-start)+('-' if b-a>7 else '.')))
                break
    return marks



def glyph_check(image,x,y,w,h,v):
    if not (re.fullmatch(r'\([HIl1İı|]{1,4}\)',v) or 'ü' in v):return v
    patch=np.asarray(image.crop((x,y,x+w,y+h)))<150
    boxes=segments(patch)
    if v.startswith('(') and 3<=len(boxes)<=5 and h>22:
        for a,b in boxes[1:-1]:
            col=patch[:,a:b]
            if not (2<=b-a<=6 and .74*h<=col.any(axis=1).sum()<=.92*h and col.sum(axis=0).max()>=.7*h):return v
        return '('+'I'*(len(boxes)-2)+')'
    if len(boxes)!=len(v):return v
    for i,c in enumerate(v):
        if c!='ü':continue
        a,b=boxes[i]
        col=patch[:,a:b]
        parts=spans(col.any(axis=1))
        if len(parts)!=2:continue
        top,end=parts[0]
        accent=col[top:end]
        if end-top<4 or end-top>h*.32 or len(spans(accent.any(axis=0)))!=1:continue
        # A circumflex has one apex and two feet, unlike two dots.
        if len(spans(accent[0]))==1 and len(spans(accent[-2]))==2 and accent[0].sum()<accent[-2].sum():
            v=v[:i]+'û'+v[i+1:]
    return v

def read_again(image,words,api):
    from PIL import ImageOps
    # Reject isolated rules. Preserve actual punctuation and dates.
    header=bool(re.match(r'^[ (|]*(19|20)\d\d',' '.join(t[4] for t in words)))
    out=[]
    for i,(x,y,w,h,v,confidence) in enumerate(words):
        if x==0 and w<=15 and len(v)==1 and (confidence<80 or v=='|'):continue
        if header and h<3:continue
        v=glyph_check(image,x,y,w,h,v)
        if v in ('—','–','-') and h>2*w and np.count_nonzero(np.asarray(image.crop((x,y,x+w,y+h)))<150)<10:continue
        if v in ('—-','–-','—–') and h<8:v='—'
        numeric=i==0 and bool(re.fullmatch(r'[SOBIl0-9]{1,3}\.',v)) and not v[:-1].isdigit() and x<170 and h>=20
        retry=confidence<35 and len(v)>2 and v.isalpha() and h>=18
        if api and (numeric or retry):
            box=image.crop((max(x-2,0),max(y-2,0),min(x+w+2,image.width),min(y+h+2,image.height)))
            reads=[]
            try:
                api.SetPageSegMode(7)
                api.SetVariable('tessedit_char_whitelist','0123456789.' if numeric else '')
                for scale in (1,2):
                    api.SetImage(ImageOps.expand(box.resize((box.width*scale,box.height*scale)),20,255))
                    reads.append((api.GetUTF8Text().strip(),api.MeanTextConf()))
            finally:
                api.SetVariable('tessedit_char_whitelist','')
                api.SetPageSegMode(6)
            value=reads[0][0]
            if value==reads[1][0] and min(t[1] for t in reads)>=90:
                if numeric and re.fullmatch(r'\d{1,3}\.',value) and len(value)==len(v) and all(a==b for a,b in zip(v,value) if a.isdigit()):
                    v=value
                elif retry and value.replace(' ','')==v:
                    v=value
        out.append((x,y,w,h,v))
    return out

def visual_text(image,tsv,api=None):
    # Bind by layout coordinates, never by question number or expected answer.
    lines={}
    for raw in tsv.splitlines():
        row=raw.split('\t',11)
        if len(row)!=12 or row[0]!='5':continue
        lines.setdefault(tuple(row[1:5]),[]).append((*map(int,row[6:10]),row[11],float(row[10])))
    options=roman_lines(image)
    marks=premise_rows(image) if options else []
    result=[]
    for raw_words in lines.values():
        words=read_again(image,raw_words,api)
        if not words:continue
        s=' '.join(w[-1] for w in words)
        y=np.median([t+h/2 for x,t,w,h,v in words])
        hit=[o for a,b,o in options if a<=y<=b]
        if len(hit)==1 and re.search(r'A\s*\)',s) and re.search(r'E\s*\)',s) and 'Yalnız' in s:
            s=' '.join(k+') '+v for k,v in zip('ABCDE',hit[0]))
        else:
            for a,b,x,end,mark in marks:
                if not a<=y<=b:continue
                # Require a complete group of independently measured markers.
                near= [k for k,l,v in options if k>b and k-b<1250]
                if not near:continue
                stop=min(near)
                series=[m[-1].rstrip('.-') for m in marks if stop-1250<m[0]<stop and abs(m[2]-x)<=6]
                if series not in (['I','II'],['I','II','III']):continue
                left=[];right=[]
                for u,t,w,h,v in words:
                    if u+w<x-12:left.append(v)
                    elif u>=end+4:right.append(v)
                    elif u+w>end+10 and '-' in v and mark.endswith('-'):
                        right.append(v.split('-',1)[-1])
                    elif u+w>end+10 and v not in ('—','–','-'):break
                else:
                    if (not left or re.fullmatch(r'\d{1,3}[.)]', ' '.join(left))) and right:
                        s=' '.join(left+[mark]+right)
        result.append(s)
    return '\n'.join(result)
