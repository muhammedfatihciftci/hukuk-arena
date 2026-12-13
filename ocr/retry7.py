"""Targeted recovery of missing PDF7 pilot questions. No writes to live questions."""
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
import pypdfium2 as pdfium
import tesserocr
from PIL import Image, ImageOps

from batch6 import BOOKS, MODEL, groups
from engine7 import contiguous, parse_native, KEYS
from full6 import valid
from vision6 import clean_page

def alternate_page(mu, doc, number, api, mode):
    # Separate rasterizers, scales and layout modes. Both use the same Turkish
    # Tesseract model; agreement is not independent-engine verification.
    if mode == "psm3":
        page = mu[number-1]
        scale = 3300 / page.rect.height
        pix = page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),colorspace=pymupdf.csGRAY,alpha=False)
        image = Image.frombytes("L",(pix.width,pix.height),pix.samples)
        w,h = image.size
        image = ImageOps.autocontrast(image.crop((int(w*.025),int(h*.06),int(w*.975),int(h*.985))),cutoff=1)
        psm = 3
    else:
        page = doc[number-1]
        try:
            image = page.render(scale=3600/page.get_height(),grayscale=True).to_pil().copy()
        finally:
            page.close()
        image = clean_page(image)
        psm = 4
    api.ClearAdaptiveClassifier()
    api.SetPageSegMode(psm)
    api.SetImage(image)
    api.SetSourceResolution(300)
    return api.GetUTF8Text()

def run(api, baseline):
    meta = api.rpc("v7_retry_get", {"baseline_key":baseline})
    book = meta["book"]
    info = BOOKS[book]
    if meta["hash"] != info["sha"]:
        raise RuntimeError("Unexpected source edition")
    refs = meta["rows"]
    print("Targeted missing questions:",len(refs),flush=True)
    if not refs:
        print("Retry summary:",json.dumps(api.rpc("v7_retry_summary",{"baseline_key":baseline}),sort_keys=True),flush=True)
        return
    model = Path(os.environ["OCR6_MODEL_DIR"])
    if hashlib.sha256((model/"tur.traineddata").read_bytes()).hexdigest()!=MODEL:
        raise RuntimeError("Model hash mismatch")
    with tempfile.TemporaryDirectory(prefix="pdf7-retry-") as tmp:
        path = Path(tmp)/"source.pdf"
        path.write_bytes(api.pdf(book))
        if hashlib.sha256(path.read_bytes()).hexdigest()!=info["sha"]:
            raise RuntimeError("Source hash mismatch")
        pending = {r["ordinal"]:r for r in refs}
        def send(rows):
            for off in range(0,len(rows),20):
                api.rpc("v7_retry_record",{"baseline_key":baseline,"rows":rows[off:off+20]})
        with pymupdf.open(str(path)) as mu, tesserocr.PyTessBaseAPI(path=str(model.resolve()),lang="tur",psm=6,oem=1) as tess:
            doc=pdfium.PdfDocument(str(path))
            try:
                for block,category,topic in groups(info,set(range(1,info["pages"]+1))):
                    lo,hi=block[0],block[-1]
                    wanted=[r for r in pending.values() if lo<=r["reference"]["source_page"]<=hi]
                    if not wanted:
                        continue
                    pages={p for r in wanted for p in range(max(lo,r["reference"]["source_page"]-1),min(hi,r["reference"]["source_page"]+1)+1)}
                    index={}
                    for mode in ("psm3","psm4"):
                        lookup={}
                        for chunk in contiguous(pages):
                            texts={p:alternate_page(mu,doc,p,tess,mode) for p in chunk}
                            for c in parse_native(texts,category,topic):
                                c["book"]=book
                                lookup.setdefault((c["source_page"],c["number"]),[]).append(c)
                        index[mode]=lookup
                    rows=[]
                    for r in wanted:
                        ref=r["reference"]
                        readings={}
                        for mode,lookup in index.items():
                            hits=lookup.get((ref["source_page"],ref["number"]),[])
                            if len(hits)==1 and valid(hits[0],ref,book):
                                readings[mode]={k:hits[0].get(k) for k in KEYS}
                        rows.append({"ordinal":r["ordinal"],"readings":readings})
                    send(rows)
                    for r in wanted:
                        pending.pop(r["ordinal"])
                    print("Retry chapter:",lo,"questions:",len(rows),"pages:",len(pages),flush=True)
            finally:
                doc.close()
        send([{"ordinal":o,"readings":{}} for o in sorted(pending)])
    summary=api.rpc("v7_retry_summary",{"baseline_key":baseline})
    if summary["target"]!=summary["processed"]:
        raise RuntimeError("Incomplete retry")
    print("Retry summary:",json.dumps(summary,sort_keys=True),flush=True)

if __name__=="__main__":
    try:
        cli=argparse.ArgumentParser(description=__doc__)
        cli.add_argument("--baseline",required=True)
        args=cli.parse_args()
        run(importlib.import_module("import").API(),args.baseline)
    except Exception:
        print("PDF7 retry stopped; inspect private checkpoints.",file=sys.stderr)
        sys.exit(1)
