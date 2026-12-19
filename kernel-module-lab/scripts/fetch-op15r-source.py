#!/usr/bin/env python3
"""Fetch pinned sources into an isolated Docker volume. Never accesses a device."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import urllib.request

LAB = Path(__file__).resolve().parents[1]


def fetch(name, url, root, strip, expected):
    trees, archives = root / "trees", root / "archives"
    trees.mkdir(parents=True, exist_ok=True)
    archives.mkdir(parents=True, exist_ok=True)
    target = trees / name
    marker = target / ".source-url"
    if target.exists():
        if marker.exists() and marker.read_text().strip() == url:
            print(name, "already available", flush=True)
            return
        raise RuntimeError(f"Refusing existing unrecognized tree {target}")
    archive = archives / (name + ".tar.gz")
    if not archive.exists():
        partial = archives / (name + ".partial")
        digest = hashlib.sha256()
        total = 0
        print("Downloading", name, flush=True)
        with urllib.request.urlopen(url, timeout=120) as response, partial.open("wb") as out:
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
                digest.update(chunk)
                total += len(chunk)
                if total % (128 * 1024 * 1024) == 0:
                    print(name, total // (1024 * 1024), "MiB", flush=True)
        if not total:
            raise RuntimeError(f"Empty archive for {name}")
        partial.replace(archive)
        (archives / (name + ".sha256")).write_text(digest.hexdigest() + "\n")
    with tempfile.TemporaryDirectory(prefix=name + "-", dir=trees) as temp:
        command = ["tar", "-xzf", str(archive), "--no-same-owner", "-C", temp]
        if strip:
            command.append("--strip-components=1")
        subprocess.run(command, check=True)
        for item in expected:
            if not (Path(temp) / item).exists():
                raise RuntimeError(f"Missing {item} in {name}")
        (Path(temp) / ".source-url").write_text(url + "\n")
        Path(temp).rename(target)
    print("Ready", name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    lock = json.loads((LAB / "source-lock.json").read_text())
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    markers = {"kernel": ["Makefile", "arch/arm64"], "ksun": ["kernel/Kbuild"],
               "susfs": ["kernel_patches"], "patches": ["common/fake_config.patch"],
               "workflow": ["scripts/kernel_fix_patches/apply_kernel_compat.py"],
               "bbg": ["Kconfig", "setup.sh"]}
    jobs = []
    for name, (repo, sha) in lock["github_sources"].items():
        jobs.append((name, f"https://codeload.github.com/{repo}/tar.gz/{sha}",
                     root, True, markers[name]))
    clang = lock["clang"]
    url = f'{clang["base"]}/+archive/{clang["commit"]}/{clang["directory"]}.tar.gz'
    jobs.append(("clang", url, root, False, ["bin/clang", "bin/ld.lld"]))
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda job: fetch(*job), jobs))


if __name__ == "__main__":
    main()
