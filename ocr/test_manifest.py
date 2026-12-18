"""Run public unit tests alone, or pass private root and lock for integration tests."""
import copy
import sys
import tempfile
import unittest
import ast
from pathlib import Path
import json
import build_manifest as m

inputs = sys.argv[1:3] if len(sys.argv)==3 and not sys.argv[1].startswith("-") else []
schema=json.loads(Path(m.__file__).with_name("audit_manifest.schema.json").read_bytes())


class Unit(unittest.TestCase):
    def test_duplicates(self):
        with self.assertRaises(ValueError):
            m.index([{"id":1},{"id":1}])

    def test_option_boundary(self):
        q=dict(id=1,stem="test",choices=["a","bc","d","e","f"],correct=0)
        self.assertNotEqual(m.fingerprint([q]),m.fingerprint([dict(q,choices=["ab","c","d","e","f"])]))

    def test_publish_denied(self):
        rule=schema["properties"]["records"]["items"]["properties"]["publish_ready"]
        for value in (True,0,None):
            with self.assertRaises(ValueError):
                m.validate_schema(value,rule)

    def test_minimum_fields(self):
        rule=schema["properties"]["records"]["items"]
        with self.assertRaises(ValueError):
            m.validate_schema({"question_id":1},rule)

    def test_offline_dependencies(self):
        tree=ast.parse(Path(m.__file__).read_text(encoding="utf-8-sig"))
        deps={x.name for n in ast.walk(tree) if isinstance(n,ast.Import) for x in n.names}
        deps.update(n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom))
        self.assertLessEqual(deps,{"json","hashlib","pathlib","collections","zipfile","argparse"})


@unittest.skipUnless(inputs,"private archives required")
class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(inputs[0])
        cls.lock=json.loads(Path(inputs[1]).read_bytes())
        cls.src=m.load(cls.root,cls.lock)
        cls.doc=m.build(cls.src,cls.lock)
        cls.rows=cls.doc["records"]

    def test_missing(self):
        with self.assertRaises(ValueError):
            m.build(dict(self.src,audit=self.src["audit"][:-1]),self.lock)

    def test_tampered_draft(self):
        data=copy.deepcopy(self.src["drafts"])
        data[0]["stem"]+="!"
        with self.assertRaises(ValueError):
            m.build(dict(self.src,drafts=data),self.lock)

    def test_stale_snapshot(self):
        with self.assertRaises(ValueError):
            m.build(self.src,dict(self.lock,live_fingerprint="0"*64))

    def test_bad_archive(self):
        with self.assertRaises(ValueError):
            m.load(self.root,dict(self.lock,archive147="bad"))

    def test_special(self):
        r=next(x for x in self.rows if x["question_id"]==5368)
        self.assertEqual(r["answer_key_status"],"conflict")
        self.assertIsNone(r["evidence"]["draft147"])
        self.assertEqual(r["evidence"]["special148"]["id"],5368)

    def test_prior_ready_is_not_publishable(self):
        old=[r for r in self.rows if r["previous_ready"]]
        self.assertEqual(len(old),209)
        self.assertFalse(any(r["publish_ready"] for r in self.rows))
        self.assertEqual(sum(r["answer_key_status"] in ("unresolved","conflict") for r in old),9)
        self.assertEqual(sum("TEXT_EVENT" in r["review_reasons"] for r in old),2)

    def test_split_and_repeatability(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            m.export(self.doc,p)
            before={q.name:q.read_bytes() for q in p.glob("*.json")}
            m.export(m.build(m.load(self.root,self.lock),self.lock),p)
            self.assertEqual(before,{q.name:q.read_bytes() for q in p.glob("*.json")})
            manual=json.loads(before["manual_review.json"])
            adapted=json.loads(before["adapted_questions.json"])
            self.assertEqual((len(manual),len(adapted)),(861,153))
            self.assertTrue(all(x["status"]=="NEEDS_MANUAL_REVIEW" for x in manual))
            self.assertTrue(all(x["status"]=="OUT_OF_SCOPE" for x in adapted))
            self.assertFalse({r["question_id"] for r in manual}&{r["question_id"] for r in adapted})

    def test_legal_stale(self):
        legal=copy.deepcopy(self.src["legal"])
        legal[0]["binding"]="invalid"
        with self.assertRaises(ValueError):
            m.build(dict(self.src,legal=legal),self.lock)


if __name__=="__main__":
    unittest.main(argv=[sys.argv[0]] if inputs else None,verbosity=2)
