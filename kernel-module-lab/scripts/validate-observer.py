#!/usr/bin/env python3
"""Validate versioned imports and metadata of the offline observer build."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location("abi", Path(__file__).with_name("compare-abi.py"))
abi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(abi)


def modinfo_value(data: bytes, key: str) -> str:
    prefix = key.encode("ascii") + b"="
    fields = abi.elf_sections(data).get(".modinfo", b"").split(b"\0")
    values = [field[len(prefix):].decode("utf-8") for field in fields if field.startswith(prefix)]
    if len(values) != 1:
        raise ValueError(f"Esperado um campo {key} em .modinfo")
    return values[0]


def validate(observer: bytes, target: bytes, exports: dict[str, int], release: str) -> dict:
    observer_magic = modinfo_value(observer, "vermagic")
    target_magic = modinfo_value(target, "vermagic")
    observer_versions = abi.module_versions(observer)
    target_versions = abi.module_versions(target)
    missing = sorted(observer_versions.keys() - exports.keys())
    mismatched = sorted(name for name in observer_versions.keys() & exports.keys()
                        if observer_versions[name] != exports[name])
    target_comparison = abi.compare(target_versions, exports)
    observer_parts, target_parts = observer_magic.split(), target_magic.split()
    flags_match = observer_parts[1:] == target_parts[1:]
    passed = (bool(observer_versions) and not missing and not mismatched
              and observer_parts[0] == release and flags_match
              and target_comparison["module_layout_matches"]
              and target_comparison["different_crc"] == 0)
    return {
        "offline_checks_passed": passed,
        "observer_sha256": hashlib.sha256(observer).hexdigest(),
        "observer_vermagic": observer_magic,
        "target_vermagic": target_magic,
        "vermagic_flags_match": flags_match,
        "observer_versioned_imports": len(observer_versions),
        "observer_missing_exports": missing,
        "observer_crc_mismatches": mismatched,
        "target_kernel_exports_comparison": target_comparison,
        "runtime_tested": False,
        "display_165_enabled": False,
        "note": "A comparação cobre símbolos exportados pelo kernel compilado. Dependências de fabricante e carregamento não foram validados.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observer", type=Path, required=True)
    parser.add_argument("--target-module", type=Path, required=True)
    parser.add_argument("--symvers", type=Path, required=True)
    parser.add_argument("--release", default="6.12.38-android16-OP-WILD")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = validate(args.observer.read_bytes(), args.target_module.read_bytes(),
                          abi.read_symvers(args.symvers.read_text(encoding="utf-8")), args.release)
        report = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            args.output.write_text(report, encoding="utf-8")
        print(report, end="")
        return 0 if result["offline_checks_passed"] else 2
    except (OSError, ValueError, IndexError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
