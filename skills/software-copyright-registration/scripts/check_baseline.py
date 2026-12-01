"""Compare an explicitly scoped local snapshot with a frozen Git commit."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path, PurePosixPath


def git(repo, *args):
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo), *args],
        check=True, capture_output=True,
    ).stdout


def blob_digest(data, algorithm):
    prefix = f"blob {len(data)}\0".encode("ascii")
    return hashlib.new(algorithm, prefix + data).hexdigest()


def compare(repo, snapshot, commit, files):
    algorithm = git(repo, "rev-parse", "--show-object-format").decode("ascii").strip()
    width = hashlib.new(algorithm).digest_size * 2
    if re.fullmatch(rf"[a-fA-F0-9]{{{width}}}", commit) is None:
        raise ValueError("Use a full Git commit ID")
    if git(repo, "cat-file", "-t", commit).strip() != b"commit":
        raise ValueError("The supplied object is not a commit")
    if not isinstance(files, list) or not files or len(files) != len(set(files)):
        raise ValueError("Provide a nonempty ordered list of unique file paths")
    tree = git(repo, "rev-parse", f"{commit}^{{tree}}").decode("ascii").strip()
    entries = {}
    for raw in git(repo, "ls-tree", "-rz", "--full-tree", tree).split(b"\0"):
        if raw:
            fields, filename = raw.split(b"\t", 1)
            mode, kind, oid = fields.split()
            if mode in (b"100644", b"100755") and kind == b"blob":
                entries[filename] = oid.decode("ascii")

    counts = Counter()
    differences = []
    scope_hash = hashlib.sha256()
    for number, name in enumerate(files, 1):
        rel = PurePosixPath(name)
        if (rel.is_absolute() or not rel.parts or rel.as_posix() != name
                or ".." in rel.parts or "\\" in name or ":" in name or "\0" in name):
            raise ValueError("Unsafe or noncanonical source path")
        file = (snapshot / rel).resolve()
        if not file.is_relative_to(snapshot):
            raise ValueError("Snapshot path escapes its root")
        encoded = name.encode("utf-8")
        expected = entries.get(encoded)
        scope_hash.update(encoded + b"\0" + (expected or "-").encode("ascii") + b"\0")
        if expected is None:
            status = "not_regular_file_in_commit"
        elif not file.is_file():
            status = "missing_from_snapshot"
        else:
            data = file.read_bytes()
            if blob_digest(data, algorithm) == expected:
                status = "exact"
            elif blob_digest(data.replace(b"\r\n", b"\n"), algorithm) == expected:
                status = "crlf_only"
            else:
                status = "content_differs"

        counts[status] += 1
        if status not in ("exact", "crlf_only"):
            differences.append({"position": number, "status": status})
    return {
        "commit": commit.lower(), "tree": tree, "scope_sha256": scope_hash.hexdigest(),
        "counts": dict(counts), "differences": differences,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--scope", type=Path, required=True, help="JSON ordered list of repo-relative paths")
    args = parser.parse_args()
    try:
        scope = json.loads(args.scope.read_text(encoding="utf-8-sig"))
        result = compare(args.repo, args.snapshot.resolve(strict=True), args.commit, scope)
    except (OSError, ValueError, TypeError, subprocess.CalledProcessError):
        print("Cannot verify baseline. Check the Git commit, snapshot and scope JSON.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 1 if result["differences"] else 0


if __name__ == "__main__":
    sys.exit(main())
