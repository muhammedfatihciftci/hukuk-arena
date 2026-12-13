"""Private OCR6 pilot. Only source readings and comparisons are persisted.
No live question updates; no question text, answer keys or credentials in logs.
"""
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from batch6 import BOOKS, MODEL, sha, groups

def main():
    api = importlib.import_module("import").API()
    meta = api.rpc("v6_start", {"run_key": os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]})
    rid = meta["run_id"]
    book = meta["book"]
    info = BOOKS[book]
    if book != "anayasa" or meta["count"] != 200 or meta["hash"] != info["sha"]:
        raise RuntimeError("Unexpected pilot definition")
    refs = []
    for offset in range(0, meta["count"], 20):
        refs.extend(api.rpc("v6_get", {"run_id": rid, "offset": offset}))
    if len(refs) != meta["count"] or len({r["ordinal"] for r in refs}) != meta["count"]:
        raise RuntimeError("Incomplete reference set")
    # Include neighbouring pages so a solution or header crossing a page
    # boundary does not become a false discrepancy. Stay in mapped chapters.
    pages = {p for r in refs for p in range(max(1,r["source_page"]-1),min(info["pages"],r["source_page"]+1)+1)}
    covered = {p for block, _, _ in groups(info, pages) for p in block}
    if any(r["source_page"] not in covered for r in refs):
        raise RuntimeError("Reference outside mapped chapters")
    with tempfile.TemporaryDirectory(prefix="ocr6-") as temp:
        root = Path(temp)
        pdf = root / "source.pdf"
        pdf.write_bytes(api.pdf(book))
        if sha(pdf) != info["sha"]:
            raise RuntimeError("Source edition mismatch")
        print("Source hash verified. Pilot questions:",len(refs),"pages:",len(covered),flush=True)
        # Force actual image reading rather than trusting the older PDF layer.
        output = root / "out"
        script = Path(__file__).with_name("batch6.py")
        subprocess.run([sys.executable,str(script),"--book",book,"--pdf",str(pdf),
                        "--model-dir",os.environ["OCR6_MODEL_DIR"],"--pages",
                        ",".join(map(str,sorted(covered))),"--out",str(output),"--force-image"],
                       check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        results = list(output.glob(book+"-*.json"))
        if len(results)!=1:
            raise RuntimeError("Expected exactly one private result")
        data = json.loads(results[0].read_text("utf8"))
        if data["source_sha256"] != info["sha"] or set(map(int,data["pages"])) != covered:
            raise RuntimeError("Incomplete image reading")
        index = {}
        for c in data["drafts"]:
            index.setdefault((c["source_page"], c["number"]), []).append(c)
        # Parser refusals are counted, not silently dropped from the denominator.
        rows = []
        for ref in refs:
            hits = index.get((ref["source_page"], ref["number"]),[])
            row = {"ordinal": ref["ordinal"]}
            if len(hits)==1:
                row["candidate"] = {k:hits[0].get(k) for k in ("book","source_page","number","stem","choices","correct","exam_name","exam_year","explanation","answer_only")}
            else:
                row["decision"] = "ambiguous" if hits else "missing"
            rows.append(row)
        for i in range(0,len(rows),20):
            api.rpc("v6_record", {"run_id":rid,"rows":rows[i:i+20]})
        summary = api.rpc("v6_summary",{"run_id":rid})
        if summary["pending"] != 0 or summary["total"] != 200:
            raise RuntimeError("Incomplete result recording")
        print("Private pilot summary:",json.dumps(summary,sort_keys=True),flush=True)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Never print a traceback containing source text or a server body.
        print("OCR6 pilot stopped; inspect private database checkpoints.",file=sys.stderr)
        sys.exit(1)
