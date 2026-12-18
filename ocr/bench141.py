"""Local text-layer comparison. No OCR, internet or external services."""
import json, time, sys, os, tracemalloc
from pathlib import Path
def main(name):
    if name=='pdfplumber':import pdfplumber
    else:import pypdfium2
    refs=json.loads(Path('lab12/refs.json').read_text(encoding='utf8'))
    pages=sorted({(q['k'],q['p']) for q in refs})
    docs={};out=[]
    tracemalloc.start()
    for k,p in pages:
        start=time.perf_counter()
        if name=='pdfplumber':
            if k not in docs:docs[k]=pdfplumber.open(k+'.pdf')
            page=docs[k].pages[p-1]
            txt=page.extract_text() or ''
            page.close()
        else:
            if k not in docs:docs[k]=pypdfium2.PdfDocument(k+'.pdf')
            page=docs[k][p-1]
            text=page.get_textpage()
            txt=text.get_text_bounded()
            text.close();page.close()
        out.append([k,p,len(txt),time.perf_counter()-start])
    peak=tracemalloc.get_traced_memory()[1]
    for doc in docs.values():doc.close()
    print(json.dumps(dict(engine=name,pages=out,python_peak=peak)))
if __name__=='__main__':main(sys.argv[1])
