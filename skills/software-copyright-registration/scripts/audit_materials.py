#!/usr/bin/env python3
"""Offline structural QA for Chinese software-copyright material PDFs.

The program deliberately reports counts, rule identifiers, and page numbers only.
It never prints PDF text or input paths, which may contain source code or personal data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

try:
    import pymupdf
except ImportError:  # pragma: no cover - exercised on machines without PyMuPDF
    pymupdf = None


MM_PER_POINT = 25.4 / 72
A4_WIDTH_MM = 210.0
A4_HEIGHT_MM = 297.0
PAGE_TOLERANCE_MM = 3.0
HEADER_TOP_MM = 35.0
FOOTER_BOTTOM_MM = 25.0
SHORT_SOURCE_LINES = 50
SHORT_MANUAL_LINES = 30
SECRET_PATTERNS = {
    "private-key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", re.I),
    "api-key": re.compile(r"\b(?:sk|rk|AIza)[-_A-Za-z0-9]{16,}\b"),
    "access-token": re.compile(r"\b(?:access[_-]?token|secret[_-]?key)\s*[:=]\s*['\"]?\S{8,}", re.I),
}
PLACEHOLDER_PATTERN = re.compile(
    r"(?:TODO|FIXME|example\.com|your[_ -]?(?:name|company|project)|待填写|请填写|示例(?:公司|名称)?)",
    re.I,
)


def compact(value: str) -> str:
    """Canonical text for duplicate detection, without exposing it in output."""
    return re.sub(r"\s+", " ", value).strip()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def visual_lines(words: list[Any]) -> list[tuple[float, str]]:
    """Return visible text lines, grouped by baseline geometry."""
    if not words:
        return []
    rows: list[list[Any]] = []
    for word in sorted(words, key=lambda item: (item[3], item[0])):
        y = float(word[3])  # word bottom is less noisy than top in superscripts
        if not rows or abs(y - float(rows[-1][0][3])) > 2.5:
            rows.append([word])
        else:
            rows[-1].append(word)
    return [
        (float(row[0][3]), " ".join(str(word[4]) for word in sorted(row, key=lambda item: item[0])))
        for row in rows
    ]


def number_candidates(text: str) -> list[int]:
    text = re.sub(r"(?:共|\btotal\s*:?)\s*\d{1,4}\s*(?:页|pages?)?", "", text, flags=re.I)
    patterns = (
        r"(?:第\s*)?(\d{1,4})\s*(?:页|/\s*\d{1,4})",
        r"(?:page\s*)(\d{1,4})\b",
    )
    values: list[int] = []
    for pattern in patterns:
        values.extend(int(value) for value in re.findall(pattern, text, re.I))
    bare = compact(text)
    if re.fullmatch(r"\d{1,4}", bare):
        values.append(int(bare))
    return list(dict.fromkeys(values))


def body_rows(
    rows: list[tuple[float, str]], rect: Any, identity: str
) -> tuple[list[str], bool, list[int]]:
    """Use the identity row and footer numbering to bound rendered body text."""
    default_top = HEADER_TOP_MM / MM_PER_POINT
    default_bottom = rect.height - FOOTER_BOTTOM_MM / MM_PER_POINT
    headings = [y for y, text in rows if y <= default_top and identity in re.sub(r"\s+", "", text).casefold()]
    footer = [(y, values) for y, text in rows if y >= default_bottom and (values := number_candidates(text))]
    top = min(headings, default=default_top)
    bottom = footer[0][0] if footer else default_bottom
    values = footer[0][1] if footer else []
    return [text for y, text in rows if top < y < bottom], bool(headings), values


def audit_pdf(
    label: str,
    pdf_path: Path,
    name: str,
    version: str,
    exception_pages: set[int],
    short_limit: int,
    allow_final_short: bool = False,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    issues: list[dict[str, Any]] = []
    body_text: list[str] = []
    details: list[dict[str, Any]] = []
    expected_identity = re.sub(r"\s+", "", f"{name}{version}").casefold()

    with pymupdf.open(pdf_path) as document:
        if document.needs_pass or not len(document):
            raise RuntimeError("PDF cannot be inspected")
        for index, page in enumerate(document, start=1):
            rect = page.rect
            width_mm, height_mm = rect.width * MM_PER_POINT, rect.height * MM_PER_POINT
            rows = visual_lines(page.get_text("words"))
            body, header_found, page_numbers = body_rows(rows, rect, expected_identity)
            text = "\n".join(body)
            body_text.append(text)
            visible_lines = len(body)
            exempt = index in exception_pages or (allow_final_short and index == len(document))
            page_issues: list[str] = []
            if abs(width_mm - A4_WIDTH_MM) > PAGE_TOLERANCE_MM or abs(height_mm - A4_HEIGHT_MM) > PAGE_TOLERANCE_MM:
                page_issues.append("non_a4_portrait")
            if not body:
                page_issues.append("empty_rendered_body_text")
            if visible_lines < short_limit and not exempt:
                page_issues.append("short_visible_page")
            if not header_found:
                page_issues.append("identity_not_found_in_header")
            if not page_numbers:
                page_issues.append("logical_page_number_not_detected")
            elif page_numbers != [index]:
                page_issues.append("logical_page_number_mismatch")
            for issue in page_issues:
                issues.append({"document": label, "page": index, "rule": issue, "severity": "error"})
            details.append({
                "page": index,
                "visible_line_count": visible_lines,
                "content_sha256": sha256_text(compact(text)),
                "exception_applied": exempt,
            })

    fingerprint_groups: dict[str, list[int]] = {}
    for detail in details:
        fingerprint_groups.setdefault(detail["content_sha256"], []).append(detail["page"])
    for pages in fingerprint_groups.values():
        if len(pages) > 1:
            issues.append({"document": label, "pages": pages, "rule": "duplicate_page_content", "severity": "error"})

    corpus = "\n".join(body_text)
    for name_, pattern in SECRET_PATTERNS.items():
        count = len(pattern.findall(corpus))
        if count:
            issues.append({"document": label, "rule": "possible_" + name_, "count": count, "severity": "error"})
    # Keep the page references. A UI validation message in source code may use
    # the same words as an unfilled application template.
    placeholder_pages = [(n, len(PLACEHOLDER_PATTERN.findall(t))) for n, t in enumerate(body_text, 1)]
    placeholders = sum(count for _, count in placeholder_pages)
    if placeholders:
        issues.append({"document": label, "rule": "possible_placeholder", "count": placeholders,
                       "pages": [n for n, count in placeholder_pages if count], "severity": "warning"})
    if len(details) > 60:
        issues.append({"document": label, "rule": "ordinary_deposit_exceeds_60_pages", "severity": "error"})
    if exception_pages.difference(range(1, len(details) + 1)):
        issues.append({"document": label, "rule": "exception_page_out_of_range", "severity": "error"})
    summary = {"document": label, "pages": len(details), "page_details": details}
    return summary, issues, body_text


def compare_source_docx(path: Path, body_text: list[str]) -> list[dict[str, Any]]:
    """Compare rendered text to a DOCX whose page boundaries are explicit paragraph breaks."""
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with ZipFile(path) as archive:
        body = ElementTree.fromstring(archive.read("word/document.xml")).find("w:body", ns)
    if body is None or body.find("w:tbl", ns) is not None:
        raise ValueError("Unsupported source DOCX structure")
    pages: list[list[str]] = [[]]
    for para in body.findall("w:p", ns):
        if para.find("w:pPr/w:pageBreakBefore", ns) is not None and pages[-1]:
            pages.append([])
        if para.find(".//w:br", ns) is not None:
            raise ValueError("Unsupported inline break in source DOCX")
        pages[-1].append("".join(node.text or "" for node in para.findall(".//w:t", ns)))
    if len(pages) != len(body_text):
        return [{"document": "source", "rule": "docx_pdf_page_mapping_mismatch", "severity": "error"}]
    return [
        {"document": "source", "page": index, "rule": "docx_pdf_body_text_differs", "severity": "error"}
        for index, (page, rendered) in enumerate(zip(pages, body_text), 1)
        if "".join("".join(page).split()) != "".join(rendered.split())
    ]


def load_manifest(path: Path) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, [{"document": "manifest", "rule": "unreadable_manifest", "severity": "error"}]
    if not isinstance(value, dict) or not isinstance(value.get("pages"), list):
        return None, [{"document": "manifest", "rule": "invalid_manifest_shape", "severity": "error"}]
    return value, []


def verify_manifest(
    manifest: dict[str, Any], details: list[dict[str, Any]], source_path: Path, allow_final_short: bool
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    pages = manifest["pages"]
    submitted_pages = len(details)
    submission_indexes: list[int] = []
    valid_source_indexes: list[int] = []
    for position, item in enumerate(pages, start=1):
        if not isinstance(item, dict) or not all(key in item for key in ("source_page", "submission_page", "line_count", "sha256")):
            issues.append({"document": "manifest", "rule": "invalid_page_record", "severity": "error"})
            continue
        if not isinstance(item["source_page"], int) or item["source_page"] < 1:
            issues.append({"document": "manifest", "rule": "invalid_source_page", "severity": "error"})
        else:
            valid_source_indexes.append(item["source_page"])
        if not isinstance(item["submission_page"], int):
            issues.append({"document": "manifest", "rule": "invalid_submission_page", "severity": "error"})
        submission_indexes.append(item.get("submission_page"))
        if not isinstance(item["line_count"], int) or item["line_count"] < 1:
            issues.append({"document": "manifest", "rule": "invalid_line_count", "severity": "error"})
        elif item["line_count"] < SHORT_SOURCE_LINES and not (allow_final_short and position == len(pages)):
            issues.append({"document": "manifest", "rule": "manifest_short_source_page", "severity": "error"})
        if position <= submitted_pages and item["line_count"] != details[position - 1]["visible_line_count"]:
            issues.append({"document": "manifest", "page": position, "rule": "rendered_line_count_differs", "severity": "error"})
        if not isinstance(item["sha256"], str) or not re.fullmatch(r"[a-fA-F0-9]{64}", item["sha256"]):
            issues.append({"document": "manifest", "rule": "invalid_sha256", "severity": "error"})
    if valid_source_indexes != sorted(valid_source_indexes) or len(valid_source_indexes) != len(set(valid_source_indexes)):
        issues.append({"document": "manifest", "rule": "duplicate_source_page_mapping", "severity": "error"})
    if submission_indexes != list(range(1, len(pages) + 1)):
        issues.append({"document": "manifest", "rule": "submission_pages_not_consecutive", "severity": "error"})
    if len(pages) != submitted_pages:
        issues.append({"document": "manifest", "rule": "manifest_submitted_page_count_mismatch", "severity": "error"})
    total_pages = manifest.get("total_pages")
    if type(total_pages) is not int or total_pages < 1:
        issues.append({"document": "manifest", "rule": "invalid_full_source_page_count", "severity": "error"})
    else:
        expected = (
            list(range(1, total_pages + 1)) if total_pages <= 60
            else list(range(1, 31)) + list(range(total_pages - 29, total_pages + 1))
        )
        if valid_source_indexes != expected:
            issues.append({"document": "manifest", "rule": "source_pages_do_not_match_general_deposit", "severity": "error"})
    pdf_hash = manifest.get("pdf_sha256")
    if pdf_hash is not None:
        if not isinstance(pdf_hash, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", pdf_hash):
            issues.append({"document": "manifest", "rule": "invalid_pdf_sha256", "severity": "error"})
        elif pdf_hash.casefold() != sha256_file(source_path):
            issues.append({"document": "manifest", "rule": "source_pdf_sha256_mismatch", "severity": "error"})
    return issues


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Offline structural QA for source and manual PDFs.")
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--source-docx", type=Path)
    parser.add_argument("--manual", required=True, type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--allow-source-final-short", action="store_true")
    parser.add_argument("--manual-exception-page", action="append", type=int, default=[])
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report: dict[str, Any] = {
        "schema_version": 1,
        "result": "error",
        "documents": [],
        "issues": [],
        "human_review_required": [
            "Confirm software identity, rights ownership, dates, and publication facts against authoritative records.",
            "Review screenshots, diagrams, text legibility, and semantic consistency page by page.",
            "Confirm any exception-page justification and final online-submission requirements.",
        ],
    }
    if pymupdf is None:
        report["issues"].append({"rule": "pymupdf_unavailable", "severity": "error"})
        print(json.dumps(report, ensure_ascii=False))
        return 2
    if not args.name.strip() or not args.version.strip() or not args.source.is_file() or not args.manual.is_file():
        report["issues"].append({"rule": "invalid_input", "severity": "error"})
        print(json.dumps(report, ensure_ascii=False))
        return 2
    try:
        source, source_issues, source_body = audit_pdf(
            "source", args.source, args.name, args.version, set(), SHORT_SOURCE_LINES, args.allow_source_final_short
        )
        manual, manual_issues, _ = audit_pdf(
            "manual", args.manual, args.name, args.version, set(args.manual_exception_page), SHORT_MANUAL_LINES
        )
        report["documents"] = [source, manual]
        report["issues"].extend(source_issues + manual_issues)
        if args.source_docx is not None:
            try:
                report["issues"].extend(compare_source_docx(args.source_docx, source_body))
            except (BadZipFile, ElementTree.ParseError, KeyError, OSError, ValueError):
                report["issues"].append({
                    "document": "source", "rule": "source_docx_mapping_unavailable", "severity": "error",
                })
        if args.manifest:
            manifest, manifest_issues = load_manifest(args.manifest)
            report["issues"].extend(manifest_issues)
            if manifest is not None:
                report["issues"].extend(
                    verify_manifest(manifest, source["page_details"], args.source, args.allow_source_final_short)
                )
                report["manifest"] = {
                    "present": True,
                    "page_records": len(manifest["pages"]),
                    "logical_text_sha256_verification": "not_possible_from_pdf_alone",
                    "pdf_sha256_checked": "pdf_sha256" in manifest,
                }
        else:
            report["manifest"] = {"present": False}
    except (pymupdf.FileDataError, OSError, RuntimeError):
        report["issues"].append({"rule": "pdf_read_failure", "severity": "error"})
        print(json.dumps(report, ensure_ascii=False))
        return 2
    error_count = sum(issue.get("severity") == "error" for issue in report["issues"])
    warning_count = sum(issue.get("severity") == "warning" for issue in report["issues"])
    report["summary"] = {"errors": error_count, "warnings": warning_count}
    report["result"] = "pass" if error_count == 0 else "fail"
    print(json.dumps(report, ensure_ascii=False))
    return 0 if error_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
