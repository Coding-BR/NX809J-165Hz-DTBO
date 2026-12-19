#!/usr/bin/env python3
"""Locate missing kernel-table imports in a live kallsyms listing without retaining addresses."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

spec = importlib.util.spec_from_file_location("abi", Path(__file__).with_name("compare-abi.py"))
abi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(abi)

SYMBOL = re.compile(r"^[0-9a-fA-F]+\s+\S\s+(\S+)(?:\s+\[([^\]]+)\])?")


def summarize(text: str, needed: set[str], probe: str) -> dict:
    owners = {}
    for line in text.splitlines():
        match = SYMBOL.match(line)
        if match and (match[1] in needed or match[1] == probe):
            owners.setdefault(match[1], set()).add(match[2] or "kernel")
    module_symbols = sorted(name for name in needed if any(
        owner != "kernel" for owner in owners.get(name, ())))
    kernel_only = sorted(name for name in needed if owners.get(name) == {"kernel"})
    absent = sorted(needed - owners.keys())
    module_counts = {}
    for name in module_symbols:
        for owner in owners[name] - {"kernel"}:
            module_counts[owner] = module_counts.get(owner, 0) + 1
    return {
        "imports_missing_from_compiled_kernel_table": len(needed),
        "found_with_module_owner": len(module_symbols),
        "module_owner_counts": dict(sorted(module_counts.items())),
        "found_only_in_kernel": len(kernel_only),
        "not_found_in_kallsyms": len(absent),
        "not_found_names": absent,
        "probe_symbol_owners": sorted(owners.get(probe, ())),
        "note": "A presença em kallsyms não comprova exportação, CRC ou permissão de carregamento.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-module", type=Path, required=True)
    parser.add_argument("--symvers", type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--adb", action="store_true")
    source.add_argument("--kallsyms", type=Path)
    parser.add_argument("--probe", default="dsi_display_find_mode")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        versions = abi.module_versions(args.target_module.read_bytes())
        exports = abi.read_symvers(args.symvers.read_text(encoding="utf-8"))
        if args.adb:
            result = subprocess.run(["adb", "exec-out", "su -c 'cat /proc/kallsyms'"],
                                    capture_output=True, check=True, timeout=60)
            text = result.stdout.decode("utf-8", errors="replace")
        else:
            text = args.kallsyms.read_text(encoding="utf-8", errors="replace")
        if not any(SYMBOL.match(line) for line in text.splitlines()[:20]):
            raise ValueError("A entrada não parece ser uma listagem kallsyms")
        report = summarize(text, versions.keys() - exports.keys(), args.probe)
        output = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            args.output.write_text(output, encoding="utf-8")
        print(output, end="")
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
