"""Read-only offline comparison. Keep option anchors, uncertainty and independent review separate."""
from local146 import *
from difflib import SequenceMatcher
import csv,html
def separate(lines,f,n):
    pieces=[]
    for x in lines:
        s=plain(x)
        if not s:return None,'empty_line'
        if pieces and re.search('[a-zçğıöşü]-$',pieces[-1]) and re.match('[a-zçğıöşü]',s):
            pieces[-1]=pieces[-1][:-1]+s
        else:pieces.append(s)
    text=' '.join(pieces)
    if re.search(r'(?i)\b(?:çözüm|cevap|yanıt)\s*[:.]',text):return None,'solution'
    opts=list(re.finditer(r'(?<!\S)([A-E])\)',text))
    if f=='stem':
        m=re.match(r'^'+str(n)+r'[.)]\s*',text)
        if not m or opts:return None,'stem_boundary'
        val=text[m.end():]
    else:
        letters=''.join(m[1] for m in opts)
        if f not in letters or letters not in 'ABCDE' or opts[0].start()!=0:return None,'option_boundary'
        j=letters.index(f)
        val=text[opts[j].end():opts[j+1].start() if j+1<len(opts) else None].strip()
        if re.search(r'(?:^|\s)(?:[0-9OG©]|Cc|GC|CO)\)',val):return None,'mixed'
    if not val:return None,'empty'
    return val,None

def classify(row,f,n,t):
    if not row['lines']:return 'unlocated',None,None
    s,err=separate([x['raw'] for x in row['lines']],f,n)
    if err:return err,None,None
    conf=min(x['confidence']for x in row['lines']) if all(x.get('confidence') is not None for x in row['lines']) else None
    if conf is not None and not 0<=conf<=1:raise ValueError('confidence')
    if s==plain(t):return ('no_score_same' if conf is None else 'same' if conf>=.90 else 'low_same'),s,conf
    if s.replace(' ','')==plain(t).replace(' ',''):return 'spacing',s,conf
    def tokens(u):
        return re.findall(r'\d+|%|(?<!\w)[IVX]+(?!\w)|\b(?:değil\w*|yanlış\w*|olamaz\w*|en az|en fazla|yalnız\w*|gün\w*|ay|yıl\w*)\b',u)
    risks={'types':tokens(s)!=tokens(t)}
    return ('critical' if risks['types'] else 'different'),s,conf

def compare():
    db,queue=inputs();evidence=CACHE
    index={(x['id'],x['field']):x for x in read(BASE/'index.json')}
    labels={(x['id'],x['field']):x for x in read(TARGET/'visual.json')}
    matrix=Counter();results=[];counts=Counter()
    for a in queue:
        i,f=a['id'],a['field'];q=db[i];row=index[i,f]
        if row['publish'] or (i,f,q['uid'])!=(row['id'],row['field'],row['uid']):raise ValueError('Identity')
        t=q['stem'] if f=='stem' else q['choices'][F.index(f)-1]
        n=None
        if q['uid']:
            k,p,n=q['uid'].split('-')
            for pg,h in row.get('pages',{}).items():
                if sha(f'result12/{k}/sayfalar/{pg}.png')!=h:raise ValueError('Page changed')
        for v in row['lines']:
            if not q['uid'] or sha(f"result12/{k}/sayfalar/{v['p']}.png")!=v['page_sha']:raise ValueError('Page changed')
            if Path(v['file']).name!=v['file'] or sha(evidence/v['file'])!=v['sha']:raise ValueError('Image changed')
        status,s,conf=classify(row,f,n,t)
        label=labels.get((i,f))
        if label:
            if label['record']!=t or label['uid']!=a['uid']:raise ValueError('Old label')
            matrix[status,label['status']]+=1
        else:counts[status]+=1
        results.append(dict(**a,record=t,method=row['method'],reading=s,confidence=conf,result=status,
            images=[v['file']for v in row['lines']],manual=label['status'] if label else None))
    save(BASE/'comparison.json',results)
    stats=dict(total=len(results),pending=dict(counts),controls=[list(k)+[c] for k,c in sorted(matrix.items())],images=sum(len(x['images'])for x in results))
    save(BASE/'stats.json',stats);print(stats)
if __name__=='__main__':compare()
