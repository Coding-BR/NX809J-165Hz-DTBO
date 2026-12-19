#!/usr/bin/env python3
"""Compare versioned imports in an AArch64 module with a reference Module.symvers."""
import argparse
import json
from pathlib import Path
import struct
import sys


def elf_sections(data: bytes) -> dict[str, bytes]:
    if data[:6] != b"\x7fELF\x02\x01" or len(data) < 64:
        raise ValueError("Esperado ELF64 little-endian")
    if struct.unpack_from("<H", data, 18)[0] != 183:
        raise ValueError("Esperado ELF AArch64")
    offset = struct.unpack_from("<Q", data, 40)[0]
    size, count, names_index = struct.unpack_from("<HHH", data, 58)
    if size < 64 or not count or names_index >= count or offset + size * count > len(data):
        raise ValueError("Tabela de seções inválida")
    headers = [struct.unpack_from("<IIQQQQIIQQ", data, offset + i * size)
               for i in range(count)]
    names_header = headers[names_index]
    names = data[names_header[4]:names_header[4] + names_header[5]]
    result = {}
    for header in headers:
        name_offset, kind, _, _, start, length, *_ = header
        if name_offset >= len(names):
            raise ValueError("Nome de seção inválido")
        name = names[name_offset:names.index(b"\0", name_offset)].decode("ascii")
        if kind != 8:
            if start + length > len(data):
                raise ValueError("Seção fora do arquivo")
            result[name] = data[start:start + length]
    return result


def module_versions(data: bytes) -> dict[str, int]:
    sections = elf_sections(data)
    if "__version_ext_names" in sections and "__version_ext_crcs" in sections:
        names = sections["__version_ext_names"].rstrip(b"\0").split(b"\0")
        crcs = sections["__version_ext_crcs"]
        if len(crcs) != len(names) * 4:
            raise ValueError("Versionamento estendido inválido")
        return {name.decode(): struct.unpack_from("<I", crcs, i * 4)[0]
                for i, name in enumerate(names)}
    raw = sections.get("__versions", b"")
    if not raw or len(raw) % 64:
        raise ValueError("Seção __versions inválida")
    versions = {}
    for i in range(0, len(raw), 64):
        crc = struct.unpack_from("<Q", raw, i)[0] & 0xffffffff
        name = raw[i + 8:i + 64].split(b"\0", 1)[0].decode()
        if name:
            versions[name] = crc
    return versions


def read_symvers(text: str) -> dict[str, int]:
    result = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 4:
            result[fields[1]] = int(fields[0], 16)
    if not result:
        raise ValueError("Module.symvers vazio")
    return result


def compare(target: dict[str, int], reference: dict[str, int]) -> dict:
    common = target.keys() & reference.keys()
    matches = sorted(k for k in common if target[k] == reference[k])
    mismatches = sorted(k for k in common if target[k] != reference[k])
    return {
        "target_imports": len(target),
        "reference_exports": len(reference),
        "common": len(common),
        "matching_crc": len(matches),
        "different_crc": len(mismatches),
        "module_layout_matches": ("module_layout" in common
                                  and target["module_layout"] == reference["module_layout"]),
        "different_examples": mismatches[:12],
        "note": "A comparação é parcial e não certifica ABI, assinatura ou carregamento.",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target-module", type=Path, required=True)
    p.add_argument("--symvers", type=Path, required=True)
    args = p.parse_args()
    try:
        result = compare(module_versions(args.target_module.read_bytes()),
                         read_symvers(args.symvers.read_text(encoding="utf-8")))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        sys.exit(2 if result["different_crc"] or not result["module_layout_matches"] else 0)
    except (OSError, ValueError, struct.error) as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)
