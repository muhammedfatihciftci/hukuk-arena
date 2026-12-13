"""Conservative preflight for private OCR drafts. Never infer Roman values."""
import re
import unicodedata
from datetime import date
from quality import parse_v2

def ordered(body):
    lines = unicodedata.normalize("NFC",body).replace("\u00ad","").splitlines()
    # Split only when two separately numbered columns have exam headers.
    anchors = [m.start(1) for line in lines
               for m in [re.search(r"\S {6,}((?:19|20)\d\d\s+\S+)",line)] if m]
    if anchors:
        split = sorted(anchors)[len(anchors)//2]
        left,right = [x[:split].rstrip() for x in lines],[x[split:] for x in lines]
        if all(re.search(r"(?m)^\s*(?:19|20)\d\d\s+",s) and
               re.search(r"(?m)^\s*\d{1,3}[.)] ",s)
               for s in map("\n".join,(left,right))) and not any(
                   x[split-1:split+1].strip() == x[split-1:split+1] and len(x)>split
                   for x in lines):
            lines=left+right
    return "\n".join(x for x in lines if not re.fullmatch(
        r"\s*(?:Sayfa\s+)?\d{1,4}\s*/\s*\d{1,4}\s*",x,re.I))

def risk(q):
    stem=q["stem"]
    options=q["choices"]
    if q["exam_year"]>date.today().year or re.search(r"[|�]|[?]|[.!]\s+[a-zçğıöşü]",q["exam_name"]):
        return "source_uncertain"
    if len(options)!=5 or len(set(x.casefold().strip() for x in options))!=5:
        return "duplicate_or_missing"
    if stem.count("?")!=1 or re.search(r"[|�€]|[a-zçğıöşü]{3}[A-ZÇĞİÖŞÜ][a-zçğıöşü]{2}",stem):
        return "stem_uncertain"
    for x in options:
        if re.search(r"[|�€]",x):
            return "roman_uncertain"
        if re.fullmatch(r"(?:Yalnız\s*)?[iIlİL!, VvJjeEt.]*",x) and not re.fullmatch(
            r"(?:Yalnız )?(?:I{1,3}|IV|V)(?:, (?:I{1,3}|IV|V))*(?: ve (?:I{1,3}|IV|V))?",x):
            return "roman_uncertain"
    if any(x.startswith("Yalnız I") for x in options):
        for token in set(re.findall(r"\b(?:I{1,3}|IV|V)\b"," ".join(options))):
            if not re.search(r"\b"+token+r"\s*[.)-]",stem):
                return "premise_missing"
    return None

def parse_v5(pages,category,topic):
    rows,reviews=parse_v2({p:ordered(t) for p,t in pages.items()},category,topic)
    accepted=[]
    keys=[(q["source_page"],q["number"]) for q in rows]
    for q,key in zip(rows,keys):
        reason="number_conflict" if keys.count(key)>1 else risk(q)
        if reason:
            reviews.append(dict(page=key[0],number=key[1],reason=reason,
                                excerpt=(q["stem"]+"\n"+"\n".join(q["choices"]))[:12000]))
        else:
            accepted.append(q)
    return accepted,reviews

def self_test():
    q=dict(stem="I. Bir II. İki III. Üç ifadelerinden hangileri doğrudur?",
           choices=["Yalnız I","Yalnız II","Yalnız III","I ve II","II ve III"],
           exam_year=2020,exam_name="KPSS")
    assert not risk(q)
    for bad in ("Yalnız","Yalnız |l","Yalnız ill","I veli","Lilvetli","Ivell"):
        assert risk(dict(q,choices=[bad]+q["choices"][1:])),bad
    assert risk(dict(q,stem="Bu ifadelerden hangileri doğrudur?"))
    assert risk(dict(q,exam_year=date.today().year+1))
    a="2020 KPSS\n1. Bu örnekte hangi seçenek doğrudur?\nA) Bir B) İki C) Üç D) Dört E) Beş\nÇözüm: Uzun bir açıklama."
    assert parse_v5({1:a,2:"Cevap C'dir."},"Ders","Konu")[0][0]["correct"]==2
    two="\n".join(x.ljust(60)+x.replace("1. ","2. ") for x in (a+"\nCevap C'dir.").splitlines())
    assert len(parse_v5({1:two},"Ders","Konu")[0])==2
