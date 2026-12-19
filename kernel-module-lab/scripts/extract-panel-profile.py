#!/usr/bin/env python3
"""Extract a locally audited 165 Hz panel profile. Does not access the device."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB.parent / "offline-tools"))
from audit_candidate import audit
from build_candidate import FPS, PANEL, SWITCH, TIMINGS, TRANSFER, panel_root
from fdt_inspect import dtbo_entries, parse_fdt


def encode_property(value: bytes) -> dict:
    return {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest(),
            "base64": base64.b64encode(value).decode("ascii")}


def extract(stock: bytes, candidate: bytes, reference: bytes) -> dict:
    report = audit(stock, candidate, reference)
    nodes = parse_fdt(dtbo_entries(candidate)[26][1])
    panel = panel_root(nodes)
    modes = [nodes[panel + TIMINGS + str(i)] for i in range(5)]
    if [int.from_bytes(m[FPS], "big") for m in modes] != [60, 90, 120, 144, 165]:
        raise ValueError("Modos inesperados")
    return {
        "format_version": 1,
        "panel": PANEL,
        "entry": 26,
        "source_hashes": {k: report[k] for k in
                          ("stock_sha256", "candidate_sha256", "reference_sha256")},
        "mode_165": {
            "transfer_us": int.from_bytes(modes[4][TRANSFER], "big"),
            "properties": {k: encode_property(v) for k, v in sorted(modes[4].items())},
        },
        "restore_switch_commands": {
            str(hz): encode_property(modes[i][SWITCH])
            for i, hz in enumerate((60, 90, 120, 144))
        },
        "hardware_validated": False,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("stock", "candidate", "reference", "output"):
        p.add_argument("--" + name, required=True, type=Path)
    args = p.parse_args()
    profile = extract(args.stock.read_bytes(), args.candidate.read_bytes(),
                      args.reference.read_bytes())
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(profile, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Perfil auditado salvo em {args.output}")
