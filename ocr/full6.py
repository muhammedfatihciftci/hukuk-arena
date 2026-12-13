"""OCR 6 full-book audit. Private comparisons only; never publishes or changes questions."""
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

def gate(api):
    # Called only for the trusted completed original workflow.
    run_key = os.environ["PILOT_RUN_ID"] + "-" + os.environ["PILOT_RUN_ATTEMPT"]
    meta = api.rpc("v6_start", {"run_key": run_key})
    s = api.rpc("v6_summary", {"run_id": meta["run_id"]})
    comparable = s["agreement"] + s["conflict"]
    approved = s["total"] == 200 and s["pending"] == 0 and comparable >= 160
    # Coverage measures extraction, not correctness; no repairs are authorized.
    print("Pilot coverage gate:", json.dumps(s, sort_keys=True), flush=True)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as f:
        f.write("eligible=" + ("true" if approved else "false") + "\n")

def valid(c, ref, book):
    return (c.get("book") == book and c.get("source_page") == ref["source_page"]
            and c.get("number") == ref["number"] and isinstance(c.get("stem"), str)
            and len(c["stem"].strip()) >= 15 and type(c.get("correct")) is int
            and 0 <= c["correct"] <= 4 and isinstance(c.get("choices"), list)
            and len(c["choices"]) == 5
            and all(isinstance(x, str) and x.strip() for x in c["choices"])
            and len({x.strip() for x in c["choices"]}) == 5
            and len(json.dumps(c, ensure_ascii=False)) <= 55000)

def audit(api):
    from batch6 import BOOKS, sha, groups
    book = os.environ["OCR_BOOK"]
    info = BOOKS[book]
    run_key = os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    meta = api.rpc("v6_full_start", {"run_key": run_key, "book": book})
    if meta["book"] != book or meta["hash"] != info["sha"] or not 1 <= meta["count"] <= 10000:
        raise RuntimeError("Unexpected full audit definition")
    rid = meta["run_id"]
    refs = []
    for off in range(0, meta["count"], 20):
        refs.extend(api.rpc("v6_get", {"run_id": rid, "offset": off}))
    if len(refs) != meta["count"] or len({r["ordinal"] for r in refs}) != meta["count"]:
        raise RuntimeError("Incomplete reference snapshot")
    pending = {r["ordinal"]: r for r in refs if r.get("mapping") == "unique"}
    def record(rows):
        for i in range(0, len(rows), 20):
            api.rpc("v6_record", {"run_id": rid, "rows": rows[i:i+20]})
    with tempfile.TemporaryDirectory(prefix="ocr6-full-") as temp:
        root = Path(temp)
        pdf = root / "source.pdf"
        pdf.write_bytes(api.pdf(book))
        if sha(pdf) != info["sha"]:
            raise RuntimeError("Source edition mismatch")
        print("Source hash verified. Book:", book, "target:", len(refs), flush=True)
        script = Path(__file__).with_name("batch6.py")
        for block, _, _ in groups(info, set(range(1, info["pages"]+1))):
            lo, hi = block[0], block[-1]
            wanted = [r for r in pending.values() if lo <= r["source_page"] <= hi]
            if not wanted:
                continue
            pages = {p for r in wanted for p in range(max(lo, r["source_page"]-1), min(hi, r["source_page"]+1)+1)}
            output = root / ("chapter-" + str(lo))
            subprocess.run([sys.executable, str(script), "--book", book, "--pdf", str(pdf),
                            "--model-dir", os.environ["OCR6_MODEL_DIR"], "--pages",
                            ",".join(map(str, sorted(pages))), "--out", str(output),
                            "--force-image"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            files = list(output.glob(book+"-*.json"))
            if len(files) != 1:
                raise RuntimeError("Expected exactly one private result")
            data = json.loads(files[0].read_text("utf8"))
            if data["source_sha256"] != info["sha"] or set(map(int, data["pages"])) != pages:
                raise RuntimeError("Incomplete chapter reading")
            index = {}
            for c in data["drafts"]:
                index.setdefault((c["source_page"], c["number"]), []).append(c)
            rows = []
            for ref in wanted:
                hits = index.get((ref["source_page"], ref["number"]), [])
                row = {"ordinal": ref["ordinal"]}
                if len(hits) == 1 and valid(hits[0], ref, book):
                    row["candidate"] = {k:hits[0].get(k) for k in ("book","source_page","number","stem","choices","correct","exam_name","exam_year","explanation","answer_only")}
                else:
                    row["decision"] = "ambiguous" if hits else "missing"
                rows.append(row)
            record(rows)
            for ref in wanted:
                pending.pop(ref["ordinal"])
            print("Chapter recorded:", lo, "questions:", len(rows), flush=True)
        # Unmapped chapter coverage remains explicit rather than vanishing.
        record([{"ordinal": o, "decision": "missing"} for o in sorted(pending)])
    s = api.rpc("v6_summary", {"run_id": rid})
    if s["pending"] or s["total"] != meta["count"]:
        raise RuntimeError("Incomplete audit recording")
    print("Private book summary:", book, json.dumps(s, sort_keys=True), flush=True)

if __name__ == "__main__":
    try:
        api = importlib.import_module("import").API()
        if sys.argv[1:] == ["--gate"]:
            gate(api)
        elif not sys.argv[1:]:
            audit(api)
        else:
            raise RuntimeError("Invalid command")
    except Exception:
        print("OCR6 audit stopped; inspect private checkpoints.", file=sys.stderr)
        sys.exit(1)
