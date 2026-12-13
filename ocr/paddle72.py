"""PDF Engine 7.2: independent Turkish PaddleOCR pilot. No live question writes."""
import argparse
import hashlib
import importlib
import json
import os
import sys
import tempfile
from pathlib import Path
import numpy as np
import pymupdf
from paddleocr import PaddleOCR
from engine7 import BOOKS, KEYS, contiguous, parse_native
from full6 import valid

def arrange(boxes,texts,scores):
    # Reconstruct rows by measured vertical overlap. Never synthesize words,
    # Roman numerals, answers or question numbers.
    if not len(boxes)==len(texts)==len(scores):
        raise RuntimeError("Inconsistent OCR output")
    chunks=[]
    for box,text,score in zip(boxes,texts,scores):
        x0,y0,x1,y1=map(float,box)
        if not text.strip() or y1<=y0 or x1<=x0:
            continue
        if float(score)<0.65:
            # Keep an explicit uncertainty marker: the parser must not silently
            # accept a line with a low-confidence token.
            text="\ufffd"+text
        chunks.append((x0,y0,x1,y1,text))
    rows=[]
    for x0,y0,x1,y1,text in sorted(chunks,key=lambda c:((c[1]+c[3])/2,c[0])):
        cy=(y0+y1)/2
        hit=None
        for row in reversed(rows[-4:]):
            if abs(cy-row[0])<=.40*min(y1-y0,row[1]):
                hit=row
                break
        if hit is None:
            hit=[cy,y1-y0,[]]
            rows.append(hit)
        hit[2].append((x0,x1,text))
    return "\n".join(" ".join(t for _,__,t in sorted(row[2])) for row in sorted(rows,key=lambda r:r[0]))

def read_page(doc,p,ocr):
    page=doc[p-1]
    scale=3000/page.rect.height
    pix=page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),colorspace=pymupdf.csRGB,alpha=False)
    image=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,3)
    w,h=pix.width,pix.height
    image=np.ascontiguousarray(image[int(h*.06):int(h*.985),int(w*.025):int(w*.975),::-1])
    result=list(ocr.predict(image))
    if len(result)!=1:
        raise RuntimeError("Unexpected OCR output")
    data=result[0]
    text=arrange(data["rec_boxes"],data["rec_texts"],data["rec_scores"])
    return text

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--baseline",required=True)
    a.add_argument("--full",action="store_true",help="Audit every unambiguous reference in the completed book")
    args=a.parse_args()
    # Model initialization/download occurs before any private PDF is loaded.
    ocr=PaddleOCR(device="cpu",lang="tr",ocr_version="PP-OCRv5",
        text_detection_model_name="PP-OCRv5_mobile_det",
        text_recognition_model_name="latin_PP-OCRv5_mobile_rec",
        use_doc_orientation_classify=False,use_doc_unwarping=False,
        use_textline_orientation=False,enable_mkldnn=False,
        text_det_limit_side_len=3000,text_det_limit_type="max",
        text_rec_score_thresh=0.0,cpu_threads=2)
    api=importlib.import_module("import").API()
    meta=api.rpc("v72_get",{"baseline_key":args.baseline,"offset":0})
    book=meta["book"];info=BOOKS[book]
    if info["sha"]!=meta["hash"]:
        raise RuntimeError("Wrong source edition")
    refs=meta["rows"]
    for off in range(20,meta["count"],20):
        refs.extend(api.rpc("v72_get",{"baseline_key":args.baseline,"offset":off})["rows"])
    if len(refs)!=meta["count"] or len({r["ordinal"] for r in refs})!=meta["count"]:
        raise RuntimeError("Incomplete baseline")
    eligible=[r for r in refs if r["status"]!="ambiguous"]
    if args.full:
        targets=eligible
    else:
        missing=[r for r in eligible if r["status"]=="missing"]
        controls=[r for r in eligible if r["status"] in ("agreement","conflict")]
        # Deterministic coverage sample; denominator includes every selected target.
        sampled=[controls[i*len(controls)//min(25,len(controls))] for i in range(min(25,len(controls)))]
        targets=missing+sampled
    pending={r["ordinal"]:r for r in targets if not r["recorded"]}
    print("Independent OCR target:",len(targets),"remaining:",len(pending),flush=True)
    if not pending:
        return
    with tempfile.TemporaryDirectory(prefix="pdf72-") as tmp:
        path=Path(tmp)/"source.pdf"
        path.write_bytes(api.pdf(book))
        if hashlib.sha256(path.read_bytes()).hexdigest()!=info["sha"]:
            raise RuntimeError("Source hash mismatch")
        def send(rows):
            for offset in range(0,len(rows),20):
                api.rpc("v72_record",{"baseline_key":args.baseline,"rows":rows[offset:offset+20]})
        with pymupdf.open(str(path)) as doc:
            if len(doc)!=info["pages"]:
                raise RuntimeError("Unexpected source page count")
            for i,chapter in enumerate(info["chapters"]):
                lo,topic=chapter[:2]
                if topic is None:
                    continue
                hi=info["chapters"][i+1][0]-1 if i+1<len(info["chapters"]) else info["pages"]
                cat=chapter[2] if len(chapter)>2 else info["category"]
                wanted=[r for r in pending.values() if lo<=r["reference"]["source_page"]<=hi]
                if not wanted:
                    continue
                pages={p for r in wanted for p in range(max(lo,r["reference"]["source_page"]-1),min(hi,r["reference"]["source_page"]+1)+1)}
                lookup={}
                for chunk in contiguous(pages):
                    texts={p:read_page(doc,p,ocr) for p in chunk}
                    for c in parse_native(texts,cat,topic):
                        c["book"]=book
                        # Low-confidence markers in any essential field are not accepted.
                        if "\ufffd" in json.dumps({k:c.get(k) for k in ("stem","choices","exam_name")},ensure_ascii=False):
                            continue
                        lookup.setdefault((c["source_page"],c["number"]),[]).append(c)
                rows=[]
                for r in wanted:
                    ref=r["reference"]; hits=lookup.get((ref["source_page"],ref["number"]),[])
                    row={"ordinal":r["ordinal"]}
                    if len(hits)==1 and valid(hits[0],ref,book):
                        row["candidate"]={k:hits[0].get(k) for k in KEYS}
                    else:
                        row["decision"]="ambiguous" if hits else "missing"
                    rows.append(row)
                send(rows)
                for r in wanted:
                    pending.pop(r["ordinal"])
                print("Independent chapter:",lo,"questions:",len(rows),"pages:",len(pages),flush=True)
        send([{"ordinal":o,"decision":"missing"} for o in sorted(pending)])
    summary=api.rpc("v72_summary",{"baseline_key":args.baseline})
    if summary["processed"]<len(targets):
        raise RuntimeError("Incomplete independent audit")
    print("Independent OCR summary:",json.dumps(summary,sort_keys=True),flush=True)

if __name__=="__main__":
    try:
        main()
    except Exception:
        print("PDF72 stopped; inspect private checkpoints.",file=sys.stderr)
        sys.exit(1)
