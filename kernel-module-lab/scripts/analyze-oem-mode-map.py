#!/usr/bin/env python3
"""Summarize the fixed mode mapping from a local Android disassembly."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


def parse_mapping(text: str) -> dict[str, int | str]:
    match = re.search(r"(?ms)^\.method [^\n]*\sconvertModeToValue\(I\)V\s*\n(.*?)^\.end method", text)
    if not match:
        raise ValueError("Método de conversão ausente")
    method = match[1]
    table = re.search(r"(?ms)^\s*\.packed-switch (0x[0-9a-f]+)\s*\n(.*?)^\s*\.end packed-switch", method)
    if not table:
        raise ValueError("Tabela de modos ausente")
    labels = re.findall(r":(pswitch_[0-9a-f]+)", table[2])
    first = int(table[1], 16)
    prefix = method[:method.index("packed-switch p1")]
    constants = {}
    for reg, value in re.findall(r"const(?:/16|/4)?\s+([pv]\d+),\s*(-?0x[0-9a-f]+)", prefix):
        constants[reg] = int(value, 16)
    result = {}
    for index, label in enumerate(labels, first):
        if index == 0:
            result[str(index)] = "automatic"
            continue
        block = re.search(r"(?ms)^\s*:" + label + r"\s*\n(.*?)(?=^\s*:(?:pswitch_|cond_|goto_)|\Z)", method)
        if not block:
            raise ValueError("Bloco de modo ausente")
        values = dict(constants)
        for reg, value in re.findall(r"const(?:/16|/4)?\s+([pv]\d+),\s*(-?0x[0-9a-f]+)", block[1]):
            values[reg] = int(value, 16)
        target = re.search(r"sput\s+([pv]\d+),[^\n]*->sSettingFps:I", block[1])
        if not target or target[1] not in values:
            raise ValueError(f"Conversão não constante no modo {index}")
        result[str(index)] = values[target[1]]
    if len(result) < 2:
        raise ValueError("Tabela de modos incompleta")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smali", required=True, type=Path)
    parser.add_argument("--services-jar", required=True, type=Path)
    args = parser.parse_args()
    try:
        mapping = parse_mapping(args.smali.read_text(encoding="utf-8-sig"))
        print(json.dumps({"services_jar_sha256": hashlib.sha256(args.services_jar.read_bytes()).hexdigest(),
                          "mode_to_hz": mapping,
                          "note": "Mapeamento do código do serviço. O painel pode anunciar menos modos."},
                         ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
