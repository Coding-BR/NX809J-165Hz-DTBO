#!/usr/bin/env python3
"""Create a sparse checkout of the pinned display reference."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

LAB = Path(__file__).resolve().parents[1]
ROOTS = ("vendor/qcom/opensource/display-drivers",
         "vendor/qcom/opensource/mm-drivers",
         "vendor/qcom/opensource/securemsm-kernel")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference", choices=("redmagic", "oneplus"), default="redmagic")
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError("O destino já existe")
        lock_name = "display-reference-lock.json" if args.reference == "redmagic" else "oneplus-display-reference-lock.json"
        lock = json.loads((LAB / lock_name).read_text(encoding="utf-8"))
        args.output.parent.mkdir(parents=True, exist_ok=True)

        def git(*arguments: str) -> None:
            subprocess.run(["git", "-C", str(args.output), *arguments], check=True)

        subprocess.run(["git", "init", "-q", str(args.output)], check=True)
        git("config", "core.protectNTFS", "false")
        git("config", "core.longpaths", "true")
        git("config", "core.sparseCheckout", "true")
        git("config", "core.sparseCheckoutCone", "false")
        git("remote", "add", "origin", "https://github.com/" + lock["repository"] + ".git")
        git("config", "remote.origin.promisor", "true")
        git("config", "remote.origin.partialclonefilter", "blob:none")
        patterns = ["/" + root + "/**" for root in ROOTS]
        patterns += ["/" + path for path in lock["compile_headers"]]
        (args.output / ".git/info/sparse-checkout").write_text(
            "\n".join(patterns) + "\n", encoding="utf-8", newline="\n")
        git("fetch", "--filter=blob:none", "--depth=1", "origin", lock["commit"])
        git("checkout", "--detach", "FETCH_HEAD")
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
