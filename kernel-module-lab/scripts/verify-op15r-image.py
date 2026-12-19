#!/usr/bin/env python3
"""Compare a WildKernels release with an Android boot image, without writing to the device."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import zipfile
import zlib

LAB = Path(__file__).resolve().parents[1]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def boot_kernel(data):
    if len(data) < 44 or data[:8] != b"ANDROID!":
        raise ValueError("Cabeçalho Android boot inválido")
    size = struct.unpack_from("<I", data, 8)[0]
    version = struct.unpack_from("<I", data, 40)[0]
    if version not in (3, 4) or size <= 0 or 4096 + size > len(data):
        raise ValueError("Versão ou tamanho do cabeçalho não suportado")
    return data[4096:4096 + size]


def embedded_config(image):
    for match in re.finditer(b"IKCFG_ST", image):
        start = match.end()
        if image[start:start + 3] == b"\x1f\x8b\x08":
            return zlib.decompress(image[start:], 31)
    raise ValueError("Configuração incorporada ausente")


def adb(*args):
    return subprocess.run(["adb", *args], check=True, capture_output=True).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-zip", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--boot-image", type=Path)
    group.add_argument("--adb", action="store_true", help="Lê a partição de boot ativa via root")
    args = parser.parse_args()
    lock = json.loads((LAB / "source-lock.json").read_text(encoding="utf-8"))
    release = args.release_zip.read_bytes()
    if sha256(release) != lock["release_zip_sha256"]:
        raise ValueError("SHA-256 do ZIP diverge da referência fixada")
    with zipfile.ZipFile(args.release_zip) as archive:
        image = archive.read("Image")
    config = embedded_config(image)
    if args.adb:
        slot = adb("shell", "getprop", "ro.boot.slot_suffix").decode().strip()
        if not re.fullmatch(r"_[ab]", slot):
            raise ValueError("Slot ativo desconhecido")
        data = adb("exec-out", "su", "-c", f"cat /dev/block/by-name/boot{slot}")
    else:
        data = args.boot_image.read_bytes()
    kernel = boot_kernel(data)
    report = {
        "release_image_sha256": sha256(image),
        "boot_kernel_sha256": sha256(kernel),
        "embedded_config_sha256": sha256(config),
        "image_matches_lock": sha256(image) == lock["image_sha256"],
        "boot_matches_release": kernel == image,
        "config_matches_lock": sha256(config) == lock["device_config_sha256"],
        "device_modified": False,
    }
    print(json.dumps(report, indent=2))
    return 0 if all(report[k] for k in ("image_matches_lock", "boot_matches_release",
                                        "config_matches_lock")) else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, zipfile.BadZipFile, zlib.error) as exc:
        print(f"Falha na verificação: {exc}", file=sys.stderr)
        sys.exit(1)
