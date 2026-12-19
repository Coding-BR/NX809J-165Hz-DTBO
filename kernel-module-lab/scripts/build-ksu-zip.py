#!/usr/bin/env python3
"""Build the diagnostic-only KernelSU package deterministically."""
import argparse
from pathlib import Path
import stat
import zipfile

LAB = Path(__file__).resolve().parents[1]


def build(output: Path, force: bool = False) -> None:
    inputs = {
        "module.prop": (LAB / "kernelsu/module.prop").read_bytes(),
        "action.sh": (LAB / "kernelsu/action.sh").read_bytes(),
        "skip_mount": (LAB / "kernelsu/skip_mount").read_bytes(),
        "diagnose.sh": (LAB.parent / "offline-tools/check_ksu_feasibility.sh").read_bytes(),
    }
    if output.exists() and not force:
        raise FileExistsError(f"Saída já existe: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, content in sorted(inputs.items()):
            if b"\r" in content:
                content = content.replace(b"\r\n", b"\n")
            info = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            info.create_system = 3
            mode = 0o755 if name.endswith(".sh") else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    build(args.output, args.force)
