#!/usr/bin/env python3
"""Summarize selected AArch64 display functions using LLVM objdump."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

FUNCTIONS = (
    "dsi_connector_get_modes", "dsi_conn_mode_valid", "dsi_bridge_mode_set",
    "sde_connector_get_modes", "sde_connector_mode_valid",
    "dsi_display_get_modes", "dsi_display_get_modes_helper",
    "dsi_panel_get_mode_count", "dsi_panel_get_mode",
    "dsi_display_find_mode", "dsi_display_mode_match",
    "dsi_display_validate_mode", "dsi_display_validate_mode_change",
    "dsi_display_set_mode", "dsi_display_adjust_mode_timing",
    "dsi_display_get_dfps_timing", "dsi_panel_get_fps_switch_cmd",
    "dsi_ctrl_validate_timing", "dsi_phy_validate_mode",
    "dsi_panel_switch", "dsi_panel_post_switch",
)
SYMBOL = re.compile(r"^\s*([0-9a-fA-F]+)\s+.*?\sF\s+(\S+)\s+([0-9a-fA-F]+)\s+(\S+)$")
INSTRUCTION = re.compile(r"^\s*([0-9a-fA-F]+):\s+[0-9a-fA-F]{8}\s+([a-zA-Z0-9.]+)\s*(.*)$")
RELOCATION = re.compile(r"^\s*([0-9a-fA-F]+):\s+R_AARCH64_(CALL26|JUMP26)\s+(\S+)")
BRANCH_TARGET = re.compile(r"\b0x([0-9a-fA-F]+)\s+<")


def export_names(text: str) -> set[str]:
    return {match[1] for line in text.splitlines()
            if (match := re.search(r"\s__ksymtab_(\S+)$", line))}


def run_objdump(tool: str, *args: str) -> str:
    result = subprocess.run([tool, *args], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", check=True)
    return result.stdout


def symbol_table(text: str) -> dict:
    result = {}
    for line in text.splitlines():
        match = SYMBOL.match(line)
        if match:
            address, section, size, name = match.groups()
            result.setdefault(name, []).append((section, int(address, 16), int(size, 16)))
    return result


def summarize_function(text: str, section: str, start: int, size: int, symbols: dict) -> dict:
    relocations = {}
    instructions = {}
    for line in text.splitlines():
        reloc = RELOCATION.match(line)
        if reloc:
            relocations[int(reloc[1], 16)] = (reloc[2], reloc[3])
        ins = INSTRUCTION.match(line)
        if ins:
            address = int(ins[1], 16)
            if start <= address < start + size:
                instructions[address] = (ins[2].lower(), ins[3])
    by_address = {}
    for name, entries in symbols.items():
        for sec, address, length in entries:
            if sec == section and length:
                by_address.setdefault(address, []).append(name)
    calls, tails, local = Counter(), Counter(), Counter()
    indirect = unresolved = 0
    for address, (op, operands) in instructions.items():
        if op in {"blr", "blraa", "blrab", "blraaz", "blrabz"}:
            indirect += 1
        if address in relocations:
            kind, target = relocations[address]
            (calls if kind == "CALL26" else tails)[target] += 1
        elif op == "bl":
            match = BRANCH_TARGET.search(operands)
            names = by_address.get(int(match[1], 16), []) if match else []
            if names:
                local["|".join(sorted(names))] += 1
            else:
                unresolved += 1
    return {
        "size_bytes": size,
        "instruction_count": len(instructions),
        "relocated_calls": dict(sorted(calls.items())),
        "relocated_tail_branches": dict(sorted(tails.items())),
        "resolved_local_calls": dict(sorted(local.items())),
        "indirect_call_sites": indirect,
        "unresolved_direct_calls": unresolved,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, required=True)
    parser.add_argument("--objdump", default="llvm-objdump")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--disassembly-dir", type=Path)
    args = parser.parse_args()
    try:
        table = run_objdump(args.objdump, "--syms", str(args.module))
        symbols = symbol_table(table)
        exported = export_names(table)
        if not symbols:
            raise ValueError("Tabela de símbolos de funções ausente")
        results, missing = {}, []
        for name in FUNCTIONS:
            entries = symbols.get(name, [])
            if len(entries) != 1 or not entries[0][2]:
                missing.append(name)
                continue
            section, start, size = entries[0]
            text = run_objdump(args.objdump, "-dr", f"--section={section}",
                               f"--start-address={hex(start)}",
                               f"--stop-address={hex(start + size)}", str(args.module))
            summary = summarize_function(text, section, start, size, symbols)
            if not summary["instruction_count"]:
                raise ValueError(f"Sem instruções para {name}")
            summary["exported_in_module"] = name in exported
            results[name] = summary
            if args.disassembly_dir:
                args.disassembly_dir.mkdir(parents=True, exist_ok=True)
                (args.disassembly_dir / (name + ".txt")).write_text(text, encoding="utf-8")
        report = {
            "module_sha256": hashlib.sha256(args.module.read_bytes()).hexdigest(),
            "functions": results,
            "missing_or_ambiguous_functions": missing,
            "note": "Análise estática parcial. Chamadas indiretas, código inline e execução não são resolvidos.",
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{len(results)} funções analisadas, {len(missing)} ausentes ou ambíguas")
        return 0 if not missing else 2
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
