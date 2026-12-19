#!/usr/bin/env python3
"""Compare static function shapes in the stock module and compiled reference objects."""
import argparse
import difflib
import hashlib
import importlib.util
import json
import re
from pathlib import Path
import subprocess
import sys

spec = importlib.util.spec_from_file_location("display_analysis",
                                             Path(__file__).with_name("analyze-display-module.py"))
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)

OBJECTS = ("dsi/dsi_display.o", "dsi/dsi_panel.o", "dsi/dsi_ctrl.o", "dsi/dsi_phy.o",
           "dsi/dsi_drm.o", "sde/sde_connector.o")


def inspect(tool: str, path: Path, table: dict, name: str) -> tuple[dict, list[str], list[str]]:
    entries = table.get(name, [])
    if len(entries) != 1 or not entries[0][2]:
        raise ValueError(f"Função ausente ou ambígua em {path.name} para {name}")
    section, start, size = entries[0]
    text = analysis.run_objdump(tool, "-dr", f"--section={section}",
                                f"--start-address={hex(start)}",
                                f"--stop-address={hex(start + size)}", str(path))
    summary = analysis.summarize_function(text, section, start, size, table)
    summary["relocation_count"] = sum(
        1 for line in text.splitlines()
        if (match := re.match(r"^\s*([0-9a-fA-F]+):\s+R_AARCH64_", line))
        and start <= int(match[1], 16) < start + size
    )
    ops, words = [], []
    word_pattern = re.compile(r"^\s*[0-9a-fA-F]+:\s+([0-9a-fA-F]{8})\s")
    for line in text.splitlines():
        match = analysis.INSTRUCTION.match(line)
        if match and start <= int(match[1], 16) < start + size:
            ops.append(match[2].lower())
            words.append(word_pattern.match(line)[1].lower())
    if not ops:
        raise ValueError(f"Sem instruções para {name}")
    return summary, ops, words


def display_calls(summary: dict) -> set[str]:
    calls = set(summary["relocated_calls"]) | set(summary["relocated_tail_branches"])
    for names in summary["resolved_local_calls"]:
        calls.update(names.split("|"))
    return {name for name in calls if name.startswith(("dsi_", "_dsi_"))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, required=True)
    parser.add_argument("--object-dir", type=Path, required=True)
    parser.add_argument("--objdump", default="llvm-objdump")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        stock_table = analysis.symbol_table(analysis.run_objdump(args.objdump, "--syms", str(args.stock)))
        objects = {}
        for filename in OBJECTS:
            path = args.object_dir / filename
            table = analysis.symbol_table(analysis.run_objdump(args.objdump, "--syms", str(path)))
            objects[filename] = (path, table)
        results = {}
        for name in analysis.FUNCTIONS:
            choices = [(path, table) for path, table in objects.values() if name in table]
            if len(choices) != 1:
                raise ValueError(f"Objeto de referência ambíguo ou ausente para {name}")
            path, table = choices[0]
            stock, stock_ops, stock_words = inspect(args.objdump, args.stock, stock_table, name)
            ref, ref_ops, ref_words = inspect(args.objdump, path, table, name)
            sc, rc = display_calls(stock), display_calls(ref)
            ratio = difflib.SequenceMatcher(None, stock_ops, ref_ops).ratio()
            results[name] = {
                "stock_size": stock["size_bytes"], "reference_size": ref["size_bytes"],
                "opcode_sequence_similarity": round(ratio, 4),
                "instruction_words_equal": stock_words == ref_words,
                "stock_relocations": stock["relocation_count"],
                "reference_relocations": ref["relocation_count"],
                "instruction_word_similarity": round(difflib.SequenceMatcher(None, stock_words, ref_words).ratio(), 4),
                "common_display_calls": sorted(sc & rc),
                "stock_only_display_calls": sorted(sc - rc),
                "reference_only_display_calls": sorted(rc - sc),
                "stock_indirect_calls": stock["indirect_call_sites"],
                "reference_indirect_calls": ref["indirect_call_sites"],
            }
        report = {
            "stock_sha256": hashlib.sha256(args.stock.read_bytes()).hexdigest(),
            "functions": results,
            "note": "A comparação ignora operandos e chamadas indiretas. Semelhança de opcodes não comprova equivalência semântica ou ABI.",
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{len(results)} funções comparadas")
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
