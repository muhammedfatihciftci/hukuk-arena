"""Phase 0. Offline inventory only. No SQL client, OCR invocation or network."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(obj):
    return sha(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode())


def fingerprint(rows):
    def line(q):
        values = [q["stem"], *q["choices"]]
        hashes = "".join(sha(v.encode()) for v in values)
        return str(q["id"]) + ":" + hashes + str(q["correct"])
    return sha("|".join(line(q) for q in sorted(rows, key=lambda x:x["id"])).encode())


def index(rows):
    items = {x["id"]: x for x in rows}
    require(len(items) == len(rows) and all(type(k) is int for k in items), "duplicate or invalid ID")
    return items


def load(root, lock):
    paths = {"snapshot":root / "audit141/snapshot.json",
             "archive147":root / "Hukuk-Arena-14.7-Onarim.zip",
             "archive148":root / "Hukuk-Arena-14.8-Denetim.zip"}
    for name, path in paths.items():
        require(sha(path.read_bytes()) == lock[name], "input mismatch: " + name)
    src = {"snapshot":json.loads(paths["snapshot"].read_bytes())}
    for n, names in [(147,"drafts patches held remaining answer_review visual summary"),
                     (148,"keys audit legal key_review 5368-draft")]:
        with ZipFile(paths["archive" + str(n)]) as z:
            require(not z.testzip() and len(set(z.namelist())) == len(z.namelist()), "archive integrity")
            for name in names.split():
                src[name] = json.loads(z.read(f"audit{n}/{name}.json"))
            if n == 148:
                require(sha(z.read("audit148/5368.png")) == src["5368-draft"]["image_sha"], "5368 image")
    return src


def validate_schema(value, rule):
    # Only the assertion keywords emitted in audit_manifest.schema.json are used.
    types = {"object":dict,"array":list,"string":str,"integer":int,"boolean":bool}
    if "type" in rule:
        require(type(value) is types[rule["type"]], "type mismatch")
    if "enum" in rule:
        require(value in rule["enum"], "enum mismatch")
    if "const" in rule:
        require(value == rule["const"], "constant mismatch")
    if "minLength" in rule:
        require(len(value) >= rule["minLength"], "short string")
    if "required" in rule:
        require(set(rule["required"]) <= value.keys(), "missing field")
    if "properties" in rule:
        if rule.get("additionalProperties") is False:
            require(value.keys() <= rule["properties"].keys(), "unknown field")
        for k, sub in rule["properties"].items():
            if k in value:
                validate_schema(value[k], sub)
    if "items" in rule:
        require(rule.get("minItems",0) <= len(value) <= rule.get("maxItems",len(value)), "item count")
        for item in value:
            validate_schema(item,rule["items"])


def build(src, lock):
    db, drafts, patches, audit, keys, legal, answers, open_keys = [
        index(src[k]) for k in ("snapshot","drafts","patches","audit","keys","legal","answer_review","key_review")]
    require(len(db)==1014 and db.keys()==audit.keys()==keys.keys(), "incomplete coverage")
    require(src["summary"]["snapshot"]==lock["snapshot"], "14.7 snapshot")
    require(fingerprint(src["snapshot"])==lock["live_fingerprint"], "live fingerprint")
    require(len(drafts)==140 and drafts.keys()==patches.keys() and
            len(answers)==35 and answers.keys()<=drafts.keys(), "draft coverage")
    require(legal.keys()=={i for i,r in audit.items() if r["priority"]}, "legal coverage")
    require(open_keys=={i:r for i,r in audit.items() if r["key_check"] in ("unresolved","conflict")}, "key queue")
    special=src["5368-draft"]
    require(special["id"]==5368 and 5368 not in drafts and special["publish"] is False
            and special["original_sha"]==digest(db[5368]) and special["uid"]==audit[5368]["uid"], "5368 source")
    events=defaultdict(list)
    for name in ("remaining","held","visual"):
        for rec in src[name]:
            require(rec["id"] in db, "orphan event")
            events[rec["id"]].append({"list":name,"data":rec})
    rows=[]
    for i,q in sorted(db.items()):
        a,k=audit[i],keys[i]
        orig=digest(q)
        require(q["stage"] in ("adapted","ready","review") and q["stage"]==a["stage"]==k["stage"], "stage")
        require(len(q["choices"])==5 and type(q["correct"]) is int and 0<=q["correct"]<=4, "shape")
        require(a["publish"] is False and k["publish"] is False and a["draft"]==(i in drafts), "unsafe flag")
        require(all(a[f]==v for f,v in k.items()), "key provenance")
        if i in drafts:
            require(patches[i]["original_sha"]==orig and patches[i]["draft_sha"]==digest(drafts[i])
                    and drafts[i]["publish"] is False and q["stage"]!="adapted", "draft binding")
        binding=digest([drafts.get(i,q),k])
        require(binding==a["binding"] and (i not in legal or legal[i]["binding"]==binding), "stale evidence")
        adapted=q["stage"]=="adapted"
        flags=[x for x in events[i] if x["list"]!="visual"]
        print_flag=any(set(e["data"].get("reasons",[])) & {"printed_error","print_punctuation"} for e in flags)
        ocr_flag="OCR" in q["issues"]
        # An inherited flag is a signal only. NONE also covers unresolved origins.
        reasons=[]
        if flags: reasons.append("TEXT_EVENT")
        if q["issues"]: reasons.append("LEGACY_ISSUE")
        if i in drafts: reasons.append("DRAFT_PENDING")
        if i==5368: reasons.append("FULL_SOURCE_CONFLICT")
        if i in answers: reasons.append("SELECTED_TEXT_CHANGED")
        if a["key_check"]!="single": reasons.append("KEY_"+a["key_check"].upper())
        if q["duplicate"]: reasons.append("POSSIBLE_DUPLICATE")
        if q["held"]: reasons.append("LEGACY_HOLD")
        reasons.append("LAW_"+a["legal_check"].upper() if not adapted else "OUT_OF_SCOPE")
        text_open=bool(flags or q["issues"] or i==5368)
        row=dict(question_id=i,source_type="uyarlanmis" if adapted else "cikmis",category=q["category"],
                 text_status="NEEDS_MANUAL_REVIEW" if text_open else "DRAFT_PENDING" if i in drafts else "NO_OPEN_FLAG",
                 answer_key_status=a["key_check"],legislation_status=a["legal_check"] if not adapted else "OUT_OF_SCOPE",
                 duplicate_status="SUSPECTED" if q["duplicate"] else "NOT_FLAGGED",
                 error_origin="PRINT" if print_flag and not ocr_flag else "OCR" if ocr_flag and not print_flag else "NONE",
                 origin_status="CONFLICT" if print_flag and ocr_flag else "LEGACY_SIGNAL" if print_flag or ocr_flag
                               else "UNRESOLVED" if text_open or i in drafts else "NO_SIGNAL",
                 publish_ready=False,source_hash=orig,draft_available=i in drafts or i==5368,
                 previous_ready=q["stage"]=="ready",review_reasons=reasons,
                 status="OUT_OF_SCOPE" if adapted else "NEEDS_MANUAL_REVIEW",
                 evidence=dict(snapshot=q,events=events[i],draft147=drafts.get(i),patch147=patches.get(i),
                               selected_review=answers.get(i),audit148=a,legal148=legal.get(i),
                               special148=special if i==5368 else None))
        rows.append(row)
    return {"phase":"0","inputs":lock,"records":rows}


def export(manifest, out):
    schema=json.loads(Path(__file__).with_name("audit_manifest.schema.json").read_bytes())
    validate_schema(manifest,schema)
    rows=manifest["records"]
    require(len({r["question_id"] for r in rows})==1014,"manifest IDs")
    regular=[r for r in rows if r["source_type"]=="cikmis"]
    adapted=[r for r in rows if r["source_type"]=="uyarlanmis"]
    manual=[{k:v for k,v in r.items() if k!="evidence"} for r in regular]
    def nreason(reason):
        return sum(reason in r["review_reasons"] for r in regular)
    counts=dict(regular=len(regular),adapted=len(adapted),previous_ready=sum(r["previous_ready"] for r in rows),
                text_questions=nreason("TEXT_EVENT"),text_events=sum(e["list"]!="visual" for r in regular for e in r["evidence"]["events"]),
                draft147=nreason("DRAFT_PENDING"),special148=nreason("FULL_SOURCE_CONFLICT"),
                changed_option=nreason("SELECTED_TEXT_CHANGED"),duplicates=nreason("POSSIBLE_DUPLICATE"),
                publish_ready=sum(r["publish_ready"] for r in rows))
    require(counts==dict(regular=861,adapted=153,previous_ready=209,text_questions=264,text_events=435,
                         draft147=140,special148=1,changed_option=35,duplicates=8,publish_ready=0),"inventory totals")
    counts["keys"]=Counter(r["answer_key_status"] for r in regular)
    counts["law"]=Counter(r["legislation_status"] for r in regular)
    require(counts["keys"]==dict(single=815,repeated=14,unresolved=31,conflict=1)
            and counts["law"]==dict(unchecked=821,review=18,selected_supported=22),"audit totals")
    integrity=dict(inputs=manifest["inputs"],counts=counts,manual_queue=len(manual),manifest_digest=digest(manifest))
    out.mkdir(parents=True,exist_ok=True)
    files={"audit_manifest":manifest,"manual_review":manual,"adapted_questions":adapted,"source_integrity":integrity}
    for name,data in files.items():
        (out/(name+".json")).write_bytes(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2).encode())
    return integrity


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("lock",type=Path)
    cli.add_argument("out",type=Path)
    args=cli.parse_args()
    pins=json.loads(args.lock.read_bytes())
    print(json.dumps(export(build(load(args.root,pins),pins),args.out)["counts"]))
