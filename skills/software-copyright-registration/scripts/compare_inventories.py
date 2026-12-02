"""Compare private, exact-byte SHA-256 inventories locally. Print counts and row numbers only."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import re
import sys


def inventory(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        if path.suffix.lower() == ".csv":
            reader = csv.DictReader(f)
            if not reader.fieldnames or reader.fieldnames.count("sha256") != 1:
                raise ValueError
            rows = list(reader)
        else:
            rows = json.load(f)
            if isinstance(rows, dict):
                rows = rows["files"]
    if not isinstance(rows, list) or not rows:
        raise ValueError
    out = defaultdict(list)
    for i, row in enumerate(rows, 1):
        val = row["sha256"]
        if not isinstance(val, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", val):
            raise ValueError
        out[val.lower()].append(i)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventories", nargs="+", type=Path)
    args = parser.parse_args()
    if len(args.inventories) < 2:
        parser.error("supply at least two inventories")
    try:
        if len({p.resolve() for p in args.inventories}) != len(args.inventories):
            raise ValueError
        items = [inventory(p) for p in args.inventories]
    except (OSError, ValueError, TypeError, KeyError, csv.Error):
        print("Each input must be a separate nonempty exact-byte SHA-256 inventory.", file=sys.stderr)
        return 2
    pairs = []
    for i, a in enumerate(items):
        for j in range(i+1,len(items)):
            b = items[j]
            shared = sorted(a.keys() & b.keys(), key=lambda h: a[h][0])
            pairs.append(dict(cases=[i+1,j+1], shared_unique=len(shared),
                              matches=[dict(left=a[h], right=b[h]) for h in shared]))
    print(json.dumps(dict(method="exact_file_bytes_only",
                          rows=[sum(map(len,item.values())) for item in items],pairs=pairs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
