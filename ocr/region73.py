"""PDF Engine 7.3: target missing questions and answer conflicts by measured page regions.
All OCR is local. No publication, source inference, or question updates.
"""
import argparse
import hashlib
import importlib
import json
import os
import re
import sys
import tempfile
from collections import OrderedDict
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
import pymupdf
import tesserocr
from paddleocr import PaddleOCR

from engine7 import BOOKS, KEYS, parse_native
from full6 import valid
from paddle72 import arrange
from quality import YEAR, EXAM, NUM, SOL, ANS, OPT
from vision6 import clean_page

MODEL = "e0c3338dc17503dc7d335a507c9ae01b2b46cfd07561171e1e1ac55d85e8e438"

def tsv_lines(tsv):
    groups={}
    for line in tsv.splitlines():
        v=line.split("\t",11)
        if len(v)!=12 or v[0]!="5" or not v[11].strip():
            continue
        x,y,w,h=map(int,v[6:10])
        if w<=0 or h<=0:
            continue
        groups.setdefault(tuple(v[1:5]),[]).append((x,y,w,h,v[11]))
    out=[]
    for words in groups.values():
        text=" ".join(w[4] for w in sorted(words))
        out.append((min(w[1] for w in words),max(w[1]+w[3] for w in words),text))
    return sorted(out,key=lambda t:(t[0],t[1]))

def anchors(lines):
    """Use printed year/exam plus printed number; never derive a missing number."""
    found=[]
    for i,(top,_,text) in enumerate(lines):
        if not YEAR.match(text):
            continue
        header=text
        for j in range(i+1,min(i+9,len(lines))):
            t=lines[j][2]
            if YEAR.match(t) or SOL.search(t) or ANS.search(t):
                break
            n=NUM.match(t)
            if n:
                if EXAM.search(header):
                    found.append((top,lines[j][0],int(n.group(1))))
                break
            if OPT.search(t):
                break
            header+=" "+t
    # All starts must be spatially ordered and non-overlapping.
    if any(a[1]>=b[0] for a,b in zip(found,found[1:])):
        return []
    return found

def tess_image(api,image,psm):
    api.ClearAdaptiveClassifier()
    api.SetPageSegMode(psm)
    api.SetImage(image)
    api.SetSourceResolution(300)
    api.Recognize()
    return api.GetUTF8Text(),api.GetTSVText(0)

def paddle_image(ocr,image):
    arr=np.ascontiguousarray(np.asarray(image.convert("RGB"))[:,:,::-1])
    result=list(ocr.predict(arr))
    if len(result)!=1:
        raise RuntimeError("Unexpected region OCR output")
    data=result[0]
    return arrange(data["rec_boxes"],data["rec_texts"],data["rec_scores"])

def load_page(doc,page,api):
    p=doc[page-1]
    scale=3500/p.rect.height
    pix=p.get_pixmap(matrix=pymupdf.Matrix(scale,scale),colorspace=pymupdf.csGRAY,alpha=False)
    im=clean_page(Image.frombytes("L",(pix.width,pix.height),pix.samples))
    _,tsv=tess_image(api,im,6)
    return im,anchors(tsv_lines(tsv))

def crop_regions(page,number,im,starts):
    hits=[i for i,a in enumerate(starts) if a[2]==number]
    if len(hits)!=1:
        return []
    i=hits[0]
    y=max(0,starts[i][0]-12)
    end=starts[i+1][0]-5 if i+1<len(starts) else im.height
    if end-y<80:
        return []
    return [(page,(0,y,im.width,end),im.crop((0,y,im.width,end)),i==len(starts)-1)]

def candidate(texts,ref,book,category,topic):
    rows=parse_native(texts,category,topic)
    if len(rows)!=1:
        return None
    c=rows[0]
    c["book"]=book
    if not valid(c,ref,book) or not 20<=len(c["stem"].strip())<=8000:
        return None
    if "\ufffd" in json.dumps({k:c.get(k) for k in ("stem","choices","exam_name")},ensure_ascii=False):
        return None
    return {k:c.get(k) for k in KEYS}

def read_regions(regions,ref,book,category,topic,tess,ocr):
    results={}
    for name in ("tesseract","paddle"):
        texts={}
        for page,box,image,last in regions:
            # Blank margins prevent edge characters being clipped by OCR.
            padded=ImageOps.expand(image,20,255)
            texts[page]=tess_image(tess,padded,6)[0] if name=="tesseract" else paddle_image(ocr,padded)
        c=candidate(texts,ref,book,category,topic)
        if c:
            results[name]=c
    return results

def run(api,baseline):
    meta=api.rpc("v73_get",{"baseline_key":baseline,"offset":0})
    book=meta["book"]; info=BOOKS[book]
    if meta["hash"]!=info["sha"]:
        raise RuntimeError("Unexpected source edition")
    refs=meta["rows"]
    for off in range(20,meta["target"],20):
        refs.extend(api.rpc("v73_get",{"baseline_key":baseline,"offset":off})["rows"])
    if len(refs)!=meta["target"] or len({r["ordinal"] for r in refs})!=meta["target"]:
        raise RuntimeError("Incomplete target set")
    pending=[r for r in refs if not r["recorded"]]
    print("Region targets:",book,len(refs),"remaining:",len(pending),flush=True)
    if not pending:
        return
    # Initialize external model downloads before any private document is loaded.
    ocr=PaddleOCR(device="cpu",lang="tr",ocr_version="PP-OCRv5",
        text_detection_model_name="PP-OCRv5_mobile_det",
        text_recognition_model_name="latin_PP-OCRv5_mobile_rec",
        use_doc_orientation_classify=False,use_doc_unwarping=False,
        use_textline_orientation=False,enable_mkldnn=False,
        text_det_limit_side_len=3500,text_det_limit_type="max",
        text_rec_score_thresh=0.0,cpu_threads=2)
    model=Path(os.environ["OCR6_MODEL_DIR"])
    if hashlib.sha256((model/"tur.traineddata").read_bytes()).hexdigest()!=MODEL:
        raise RuntimeError("Unexpected model")
    with tempfile.TemporaryDirectory(prefix="pdf73-") as tmp:
        path=Path(tmp)/"source.pdf"
        path.write_bytes(api.pdf(book))
        if hashlib.sha256(path.read_bytes()).hexdigest()!=info["sha"]:
            raise RuntimeError("Source hash mismatch")
        with pymupdf.open(str(path)) as doc,tesserocr.PyTessBaseAPI(path=str(model.resolve()),lang="tur",psm=6,oem=1) as tess:
            if len(doc)!=info["pages"]:
                raise RuntimeError("Source page count mismatch")
            cache=OrderedDict()
            def get_page(p):
                if p not in cache:
                    cache[p]=load_page(doc,p,tess)
                    if len(cache)>4:
                        cache.popitem(last=False)
                cache.move_to_end(p)
                return cache[p]
            rows=[]
            for r in sorted(pending,key=lambda a:(a["reference"]["source_page"],a["ordinal"])):
                ref=r["reference"]
                p=ref["source_page"];n=ref["number"]
                chapter=None
                for i,ch in enumerate(info["chapters"]):
                    end=info["chapters"][i+1][0]-1 if i+1<len(info["chapters"]) else info["pages"]
                    if ch[0]<=p<=end and ch[1] is not None:
                        chapter=(ch,end)
                        break
                regions=[];readings={}
                if chapter:
                    ch,end=chapter
                    cat=ch[2] if len(ch)>2 else info["category"]
                    im,starts=get_page(p)
                    regions=crop_regions(p,n,im,starts)
                    if regions:
                        readings=read_regions(regions,ref,book,cat,ch[1],tess,ocr)
                        if len(readings)<2 and regions[0][3] and p<end:
                            next_im,next_starts=get_page(p+1)
                            # Only extend until the next independently detected
                            # exam header. Never attach an entire unknown page.
                            if next_starts and next_starts[0][0]>80:
                                cut=next_starts[0][0]-5
                                ext=regions+[(p+1,(0,0,next_im.width,cut),next_im.crop((0,0,next_im.width,cut)),False)]
                                more=read_regions(ext,ref,book,cat,ch[1],tess,ocr)
                                if len(more)>len(readings) and all(k in more and more[k]==c for k,c in readings.items()):
                                    readings=more
                                    regions=ext
                boxes=[{"page":p,"box":list(box),"coordinate_space":"deskewed_body_3500px"} for p,box,_,__ in regions]
                rows.append({"ordinal":r["ordinal"],"readings":readings,"regions":boxes})
                if len(rows)>=5:
                    api.rpc("v73_record",{"baseline_key":baseline,"rows":rows})
                    print("Region checkpoint:",book,len(rows),flush=True)
                    rows=[]
            if rows:
                api.rpc("v73_record",{"baseline_key":baseline,"rows":rows})
    summary=api.rpc("v73_summary",{"baseline_key":baseline})
    if summary["processed"]!=summary["target"]:
        raise RuntimeError("Incomplete region audit")
    print("Region summary:",book,json.dumps(summary,sort_keys=True),flush=True)

if __name__=="__main__":
    try:
        cli=argparse.ArgumentParser(description=__doc__)
        cli.add_argument("--baseline",required=True)
        args=cli.parse_args()
        run(importlib.import_module("import").API(),args.baseline)
    except Exception:
        print("PDF73 stopped; inspect private checkpoints.",file=sys.stderr)
        sys.exit(1)
