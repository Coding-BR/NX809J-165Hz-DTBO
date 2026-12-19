#!/usr/bin/env python3
"""Export OnePlus display sources with the same pinned REDMAGIC build headers."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile

LAB = Path(__file__).resolve().parents[1]
ROOTS = ("vendor/qcom/opensource/display-drivers",
         "vendor/qcom/opensource/mm-drivers",
         "vendor/qcom/opensource/securemsm-kernel")


def blob_hash(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def verified_bytes(data: bytes, expected: str) -> bytes:
    if blob_hash(data) == expected:
        return data
    normalized = data.replace(b"\r\n", b"\n")
    if blob_hash(normalized) == expected:
        return normalized
    raise ValueError("Conteúdo local difere do blob Git")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--red-headers-tar", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        lock = json.loads((LAB / "oneplus-display-reference-lock.json").read_text(encoding="utf8"))
        red = json.loads((LAB / "display-reference-lock.json").read_text(encoding="utf8"))
        if red["commit"] != lock["header_reference_commit"]:
            raise ValueError("Referência dos cabeçalhos REDMAGIC divergente")
        if git(args.repo, "rev-parse", "HEAD").decode().strip() != lock["commit"]:
            raise ValueError("Commit OnePlus diferente do fixado")
        if hashlib.sha256(args.red_headers_tar.read_bytes()).hexdigest() != red["archive_sha256"]:
            raise ValueError("Arquivo de cabeçalhos REDMAGIC divergente")
        subprocess.run(["git", "-C", str(args.repo), "diff", "--cached", "--quiet",
                        "HEAD", "--", *ROOTS], check=True)
        entries = git(args.repo, "ls-files", "--stage", "-z", "--", *ROOTS).split(b"\0")
        files = []
        for entry in filter(None, entries):
            meta, raw = entry.split(b"\t", 1)
            mode, sha, stage = meta.decode().split()
            name = raw.decode("utf8")
            if stage != "0" or mode not in ("100644", "100755") or not any(
                    name.startswith(root + "/") for root in ROOTS):
                raise ValueError(f"Entrada Git não suportada: {name}")
            files.append((name, mode, verified_bytes((args.repo / name).read_bytes(), sha)))
        if not all(any(name.startswith(root + "/") for name, _, _ in files) for root in ROOTS):
            raise ValueError("Árvore OnePlus incompleta")
        with tarfile.open(args.red_headers_tar) as red_tar:
            for name in red["compile_headers"]:
                member = red_tar.getmember(name)
                if not member.isfile():
                    raise ValueError(f"Cabeçalho inválido: {name}")
                files.append((name, "100644", red_tar.extractfile(member).read()))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as output, tarfile.open(fileobj=output, mode="w") as tar:
            for name, mode, data in files:
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mode = 0o755 if mode == "100755" else 0o644
                info.mtime = 0
                tar.addfile(info, io.BytesIO(data))
        digest = hashlib.sha256(args.output.read_bytes()).hexdigest()
        if lock.get("archive_sha256") and digest != lock["archive_sha256"]:
            raise ValueError(f"SHA-256 divergente: {digest}")
        print(f"{len(files)} arquivos, SHA-256 {digest}")
        return 0
    except (OSError, KeyError, ValueError, subprocess.SubprocessError, tarfile.TarError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
