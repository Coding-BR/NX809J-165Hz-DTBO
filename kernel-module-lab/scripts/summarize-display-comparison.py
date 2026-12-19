#!/usr/bin/env python3
"""Summarize two reports against the same stock module."""
import argparse
import json
from pathlib import Path
import sys


def summarize(red: dict, oneplus: dict) -> dict:
    if red["stock_sha256"] != oneplus["stock_sha256"]:
        raise ValueError("Módulos stock diferentes")
    a, b = red["functions"], oneplus["functions"]
    if not a or a.keys() != b.keys():
        raise ValueError("Conjuntos de funções diferentes ou vazios")
    names = list(a)
    result = {"stock_sha256": red["stock_sha256"], "function_count": len(names)}
    for metric in ("instruction_word_similarity", "opcode_sequence_similarity"):
        pairs = [(a[n][metric], b[n][metric]) for n in names]
        result[metric] = {
            "redmagic_higher": sum(x > y for x, y in pairs),
            "oneplus_higher": sum(y > x for x, y in pairs),
            "equal": sum(x == y for x, y in pairs),
            "redmagic_mean": round(sum(x for x, _ in pairs) / len(pairs), 4),
            "oneplus_mean": round(sum(y for _, y in pairs) / len(pairs), 4),
        }
    result["identical_instruction_words"] = {
        "redmagic": [n for n in names if a[n]["instruction_words_equal"]],
        "oneplus": [n for n in names if b[n]["instruction_words_equal"]],
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--redmagic", type=Path, required=True)
    parser.add_argument("--oneplus", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = summarize(json.loads(args.redmagic.read_text(encoding="utf8")),
                           json.loads(args.oneplus.read_text(encoding="utf8")))
        text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.write_text(text, encoding="utf8")
        else:
            print(text, end="")
        return 0
    except (OSError, KeyError, ValueError, TypeError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
