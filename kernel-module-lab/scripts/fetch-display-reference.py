#!/usr/bin/env python3
"""Fetch pinned display reference files and verify their Git blob hashes."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

LAB = Path(__file__).resolve().parents[1]


def git_blob_hash(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=LAB / "build/display-reference")
    args = parser.parse_args()
    lock = json.loads((LAB / "display-reference-lock.json").read_text(encoding="utf-8"))
    try:
        for relative, expected in lock["files"].items():
            dest = args.output / relative
            if dest.exists():
                data = dest.read_bytes()
            else:
                url = ("https://api.github.com/repos/" + lock["repository"]
                       + "/git/blobs/" + expected)
                request = urllib.request.Request(url, headers={"User-Agent": "nx809j-display-lab"})
                with urllib.request.urlopen(request, timeout=60) as response:
                    blob = json.load(response)
                if blob.get("encoding") != "base64":
                    raise ValueError(f"Codificação inesperada em {relative}")
                data = base64.b64decode(blob["content"])
            if git_blob_hash(data) != expected:
                raise ValueError(f"Hash Git divergente em {relative}")
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            print(f"OK {relative}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
