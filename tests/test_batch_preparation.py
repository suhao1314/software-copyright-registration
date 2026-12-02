import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from test_offline import run_script, write_pdf


class OfflinePreparation(unittest.TestCase):
    def test_deferred_case_preserves_rules_and_gaps(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("COPYRIGHT_TEST_TMP")) as tmp:
            p = Path(tmp) / "case.json"
            self.assertEqual(run_script("case_status.py", "init", p).returncode, 0)
            for flag in (True, False):
                if not flag:
                    data = json.loads(p.read_text("utf-8"))
                    data["intake"] = {"user_portal_actions_deferred": True}
                    p.write_text(json.dumps(data), encoding="utf-8")
                res = run_script("case_status.py", "check", p, *(["--offline"] if flag else []))
                self.assertEqual(res.returncode, 1)
                answer = json.loads(res.stdout)
                self.assertEqual(answer["next_action"], "review_local_evidence_only")
                self.assertEqual(answer["normal_workflow_action"], "verify_portal_declaration_and_status")
                self.assertIn("rules.declaration_not_verified_or_incompatible", answer["gaps"])
                self.assertEqual(answer["qa"]["handoff"], "pending")

    def test_content_match_across_renames_and_duplicates(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("COPYRIGHT_TEST_TMP")) as tmp:
            a,b,c = (Path(tmp)/name for name in ("a.json","b.csv","c.json"))
            h,i,j = [hashlib.sha256(n).hexdigest() for n in (b"a\n",b"a\r\n",b"x")]
            a.write_text(json.dumps([{"sha256": n, "path": "private-file"} for n in (h,h,i)]))
            b.write_text(f"path,sha256\nrenamed,{h.upper()}\nelse,{j}\n")
            c.write_text(json.dumps({"files":[{"sha256": i}]}))
            res = run_script("compare_inventories.py",a,b,c)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertNotIn(h,res.stdout)
            self.assertNotIn("private-file",res.stdout)
            pairs = json.loads(res.stdout)["pairs"]
            self.assertEqual([x["shared_unique"] for x in pairs],[1,1,0])
            self.assertEqual(pairs[0]["matches"],[{"left":[1,2],"right":[1]}])
            for bad in ("[]",json.dumps([{"sha256":"wrong"}])):
                c.write_text(bad)
                self.assertEqual(run_script("compare_inventories.py",a,c).returncode,2)

    def test_placeholder_warning_has_page_without_excerpt(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("COPYRIGHT_TEST_TMP")) as tmp:
            s,m = (Path(tmp)/name for name in ("s.pdf","m.pdf"))
            write_pdf(s,"TODO",50)
            write_pdf(m,"Rows",30)
            res=run_script("audit_materials.py","--source",s,"--manual",m,"--name","Offline Demo","--version","V1.0")
            self.assertEqual(res.returncode,0,res.stderr)
            warnings=[i for i in json.loads(res.stdout)["issues"] if i["rule"]=="possible_placeholder"]
            self.assertEqual(len(warnings),1)
            self.assertEqual(warnings[0]["pages"],[1])
            self.assertEqual(warnings[0]["count"],50)
            self.assertNotIn("TODO",res.stdout)
