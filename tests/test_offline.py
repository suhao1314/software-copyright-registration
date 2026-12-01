"""Exercise the public guide links and script entry points with invented data."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "software-copyright-registration"


def run_script(name, *args):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(SKILL / "scripts" / name), *map(str, args)],
        capture_output=True, text=True, encoding="utf-8", check=False,
    )


def write_pdf(path, label, rows):
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=595.28, height=841.89)
        page.insert_text((44, 36), "Offline Demo V1.0")
        page.insert_text((520, 815), "Page 1/1")
        for index in range(rows):
            page.insert_text((44, 60 + 13 * index), f"{label} example row {index + 1}", fontsize=8)
        pdf.save(path)


class OfflineChecks(unittest.TestCase):
    def test_relative_document_links(self):
        files = [ROOT / "README.md", *SKILL.rglob("*.md")]
        for path in files:
            for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" in target or target.startswith("#"):
                    continue
                self.assertTrue((path.parent / target.split("#", 1)[0]).exists(), (path, target))

    def test_empty_case_directs_user_to_portal_rules(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("COPYRIGHT_TEST_TMP")) as folder:
            path = Path(folder) / "case.json"
            init = run_script("case_status.py", "init", path)
            self.assertEqual(init.returncode, 0, init.stderr)
            checked = run_script("case_status.py", "check", path, "--as-of", "2026-12-02")
            self.assertEqual(checked.returncode, 1, checked.stderr)
            report = json.loads(checked.stdout)
            self.assertEqual(report["next_action"], "verify_portal_declaration_and_status")
            self.assertNotEqual(report["portal_state"], "submitted")

    def test_baseline_matches_checked_in_file(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("COPYRIGHT_TEST_TMP")) as folder:
            directory = Path(folder)
            repo = directory / "repo"
            snapshot = directory / "snapshot"
            repo.mkdir()
            snapshot.mkdir()

            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

            git("init", "-q")
            git("config", "core.autocrlf", "false")
            name = "example.py"
            original = b"print('offline example')\n"
            (repo / name).write_bytes(original)
            git("add", name)
            git("-c", "user.name=Offline test", "-c", "user.email=test@example.invalid",
                "commit", "-qm", "Add synthetic code")
            scope = directory / "scope.json"
            scope.write_text(json.dumps([name]), encoding="utf-8")
            (snapshot / name).write_bytes(original.replace(b"\n", b"\r\n"))
            args = ("--repo", repo, "--snapshot", snapshot, "--commit", git("rev-parse", "HEAD"),
                    "--scope", scope)
            checked = run_script("check_baseline.py", *args)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertEqual(json.loads(checked.stdout)["counts"], {"crlf_only": 1})
            (snapshot / name).write_bytes(b"print('changed example')\n")
            checked = run_script("check_baseline.py", *args)
            self.assertEqual(checked.returncode, 1, checked.stderr)
            self.assertEqual(json.loads(checked.stdout)["counts"], {"content_differs": 1})

    def test_pdf_requires_body_lines(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("COPYRIGHT_TEST_TMP")) as folder:
            directory = Path(folder)
            source = directory / "source.pdf"
            manual = directory / "manual.pdf"
            short_manual = directory / "short.pdf"
            write_pdf(source, "Source", 50)
            write_pdf(manual, "Manual", 30)
            write_pdf(short_manual, "Short manual", 29)
            args = ("--source", source, "--name", "Offline Demo", "--version", "V1.0")
            checked = run_script("audit_materials.py", *args, "--manual", manual)
            self.assertEqual(checked.returncode, 0, checked.stdout or checked.stderr)
            self.assertEqual(json.loads(checked.stdout)["result"], "pass")
            checked = run_script("audit_materials.py", *args, "--manual", short_manual)
            self.assertEqual(checked.returncode, 1, checked.stderr)
            report = json.loads(checked.stdout)
            self.assertEqual(report["result"], "fail")
            issues = report["issues"]
            self.assertTrue(any(issue["rule"] == "short_visible_page" for issue in issues))


if __name__ == "__main__":
    unittest.main()
