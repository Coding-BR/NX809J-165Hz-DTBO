#!/usr/bin/env python3
"""Verify the integrity and expected structure of a locally extracted profile."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import sys

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB.parent / "offline-tools"))
from build_candidate import (FPS, ON, OSC_ON, OSC_SWITCH, PANEL, PHY, RESTORE_PREFIX,
                             RESTORE_SUFFIX, SWITCH, TRANSFER, commands)


def decode_property(item: dict) -> bytes:
    value = base64.b64decode(item["base64"], validate=True)
    if len(value) != item["bytes"] or hashlib.sha256(value).hexdigest() != item["sha256"]:
        raise ValueError("Comprimento ou SHA-256 de propriedade inválido")
    return value


def verify(profile: dict) -> dict:
    if (profile["format_version"] != 1 or profile["panel"] != PANEL or
            profile["entry"] != 26 or profile["hardware_validated"] is not False):
        raise ValueError("Identificação ou estado do perfil inesperado")
    hashes = profile["source_hashes"]
    if set(hashes) != {"stock_sha256", "candidate_sha256", "reference_sha256"} or not all(
            re.fullmatch(r"[0-9a-f]{64}", v) for v in hashes.values()):
        raise ValueError("Hashes de origem inválidos")
    mode = profile["mode_165"]
    props = {k: decode_property(v) for k, v in mode["properties"].items()}
    if (int.from_bytes(props[FPS], "big") != 165 or
            int.from_bytes(props[TRANSFER], "big") != 5454 or
            mode["transfer_us"] != 5454 or
            props[PHY] != bytes.fromhex("00 29 09 09 1a 18 09 09 09 02 04 00 24 0e")):
        raise ValueError("Temporização de 165 Hz inesperada")
    if OSC_ON not in props[ON] or OSC_SWITCH not in props[SWITCH]:
        raise ValueError("Sequência de oscilador ausente")
    commands(props[ON])
    commands(props[SWITCH])
    restore = profile["restore_switch_commands"]
    if set(restore) != {"60", "90", "120", "144"}:
        raise ValueError("Transições de retorno incompletas")
    for item in restore.values():
        data = decode_property(item)
        commands(data)
        if not data.startswith(RESTORE_PREFIX) or RESTORE_SUFFIX not in data:
            raise ValueError("Sequência de restauração inesperada")
    return {"properties": len(props), "restore_modes": sorted(map(int, restore)),
            "transfer_us": 5454, "hardware_validated": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("profile", type=Path)
    args = p.parse_args()
    try:
        print(json.dumps(verify(json.loads(args.profile.read_text(encoding="utf-8"))), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"Perfil inválido: {e}", file=sys.stderr)
        sys.exit(1)
