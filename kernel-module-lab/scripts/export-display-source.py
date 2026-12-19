#!/usr/bin/env python3
"""Export pinned display source trees from a clean sparse Git checkout."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile

LAB = Path(__file__).resolve().parents[1]
ROOTS = ("vendor/qcom/opensource/display-drivers",
         "vendor/qcom/opensource/mm-drivers",
         "vendor/qcom/opensource/securemsm-kernel",
         "kernel_platform/common/include/linux/soc/qcom/msm_mmrm.h")


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                          check=True).stdout


def blob_hash(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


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
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        lock = json.loads((LAB / "display-reference-lock.json").read_text(encoding="utf-8"))
        roots = tuple(dict.fromkeys((*ROOTS, *lock.get("compile_headers", []))))
        head = git(args.repo, "rev-parse", "HEAD").decode().strip()
        if head != lock["commit"]:
            raise ValueError("Commit do repositório diferente do fixado")
        subprocess.run(["git", "-C", str(args.repo), "diff", "--cached", "--quiet",
                        "HEAD", "--", *roots], check=True)
        entries = git(args.repo, "ls-files", "--stage", "-z", "--", *roots).split(b"\0")
        files = []
        for entry in filter(None, entries):
            meta, raw_path = entry.split(b"\t", 1)
            mode, sha, stage = meta.decode().split()
            name = raw_path.decode("utf-8")
            path = PurePosixPath(name)
            if (stage != "0" or mode not in ("100644", "100755")
                    or path.is_absolute() or ".." in path.parts
                    or not any(name == root or name.startswith(root + "/") for root in roots)):
                raise ValueError(f"Entrada Git não suportada: {name}")
            try:
                data = verified_bytes((args.repo / name).read_bytes(), sha)
            except (OSError, ValueError) as exc:
                raise ValueError(f"{name}: {exc}") from exc
            files.append((name, mode, data))
        if not all(any(name == root or name.startswith(root + "/") for name, _, _ in files) for root in roots):
            raise ValueError("Uma das árvores está ausente")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as output, tarfile.open(fileobj=output, mode="w") as archive:
            for name, mode, data in files:
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mode = 0o755 if mode == "100755" else 0o644
                info.mtime = 0
                archive.addfile(info, io.BytesIO(data))
        digest = hashlib.sha256(args.output.read_bytes()).hexdigest()
        if digest != lock["archive_sha256"]:
            raise ValueError(f"SHA-256 do arquivo exportado divergente: {digest}")
        print(f"{len(files)} arquivos exportados com hashes Git verificados: {digest}")
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
