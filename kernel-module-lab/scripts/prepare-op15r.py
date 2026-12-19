#!/usr/bin/env python3
"""Prepare an isolated OP15r source experiment using pinned WildKernels patches.

Run only inside the network-disabled Docker container documented in the README.
The pristine trees are never modified.
"""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import textwrap

TREES = Path("/work/trees")
ROOT = Path("/work/experiments")


def action_script(action, name):
    lines = action.splitlines()
    prefix = "    - name: " + name
    matches = [i for i, line in enumerate(lines) if line == prefix]
    if len(matches) != 1:
        raise ValueError(f"Etapa não encontrada: {name}")
    start = matches[0] + 1
    stop = next((i for i in range(start, len(lines))
                 if lines[i].startswith("    - ")), len(lines))
    run = next(i for i in range(start, stop) if lines[i] == "      run: |")
    body = []
    for line in lines[run + 1:stop]:
        if line.strip() and not line.startswith("        "):
            break
        body.append(line[8:] if line.startswith("        ") else "")
    script = "\n".join(body) + "\n"
    for key, value in {
        "${{ inputs.ksu_type }}": "KSUN",
        "${{ env.KERNEL_VER }}": "6.12",
        "${{ env.OP_RUST_BUILD }}": "true",
    }.items():
        script = script.replace(key, value)
    if "${{" in script:
        raise ValueError(f"Expressão não resolvida em {name}")
    if name == "Apply Other Patches":
        # The upstream tail handles external module overlays and ccache.
        # This observer experiment only needs the preceding source patches.
        script = script.split('copied_modules=""', 1)[0]
    return script


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", required=True)
    p.add_argument("--resume-from", type=int, choices=range(1, 8))
    args = p.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,50}", args.name):
        raise SystemExit("Nome de experimento inválido")
    root = ROOT / args.name
    if args.resume_from is None:
        if root.exists():
            raise SystemExit(f"Experimento já existe: {root}")
        root.mkdir(parents=True)
        platform = root / "kernel_platform"
        common = platform / "common"
        platform.mkdir()
        shutil.copytree(TREES / "kernel", common, symlinks=True)
        ksun = platform / "KernelSU-Next"
        shutil.copytree(TREES / "ksun", ksun, symlinks=True)
        bbg = platform / "Baseband-guard"
        shutil.copytree(TREES / "bbg", bbg, symlinks=True)
        (common / "drivers/kernelsu").symlink_to("../../KernelSU-Next/kernel")
        with (common / "drivers/Makefile").open("a") as f:
            f.write("\nobj-$(CONFIG_KSU) += kernelsu/\n")
        f = common / "drivers/Kconfig"
        text = f.read_text()
        pos = text.rfind("endmenu")
        if pos < 0:
            raise ValueError("endmenu ausente em drivers/Kconfig")
        f.write_text(text[:pos] + 'source "drivers/kernelsu/Kconfig"\n' + text[pos:])
        f = ksun / "kernel/Kbuild"
        text = f.read_text()
        text = text.replace("ccflags-y += -I$(KSU_KERNEL_DIR) -I$(KSU_KERNEL_DIR)/include",
                            "ccflags-y += -I$(KSU_KERNEL_DIR) -I$(KSU_KERNEL_DIR)/include -I$(KSU_KERNEL_DIR)/include/uapi")
        text = text.replace("$(src)", "$(abspath $(src))")
        text = text.replace("$(srctree)/$(abspath $(src))", "$(abspath $(srctree)/$(src))")
        text = text.replace("ccflags-y += -DKSU_VERSION=$(KSU_VERSION)", "ccflags-y += -DKSU_VERSION=33497")
        text = text.replace("ccflags-y += -DKSU_VERSION=$(KSU_VERSION_FALLBACK)", "ccflags-y += -DKSU_VERSION=33497")
        f.write_text(text)
        f = ksun / "kernel/ksu.c"
        if f.exists():
            f.write_text(f.read_text().replace(
                "#if defined(CONFIG_STACKPROTECTOR) && (defined(CONFIG_ARM64) && !defined(CONFIG_STACKPROTECTOR_PER_TASK))", "#if 0"))
        (common / "security/baseband-guard").symlink_to("../../Baseband-guard")
        with (common / "security/Makefile").open("a") as f:
            f.write("\nobj-$(CONFIG_BBG) += baseband-guard/\n")
        f = common / "security/Kconfig"
        text = f.read_text()
        pos = text.rfind("endmenu")
        insert = 'source "security/baseband-guard/Kconfig"\n'
        text = text[:pos] + insert + text[pos:] if pos >= 0 else text + "\n" + insert
        text = re.sub(r"(^\s*default[^\n]*selinux[^\n]*)", lambda m:
                      m.group(1) if "baseband_guard" in m.group(1) else m.group(1).replace("selinux", "selinux,baseband_guard"),
                      text, flags=re.M)
        f.write_text(text)
        if "#define DEFINE_LSM(lsm)" not in (common / "include/linux/lsm_hooks.h").read_text():
            raise ValueError("Infraestrutura LSM inesperada")
        subprocess.run(["patch", "-p1", "--batch", "--forward", "-i",
                        str(TREES / "patches/common/bbg/0001-Enable-abl-and-efisp-flashing-for-efisp-exploit-devices.patch")],
                       cwd=platform, check=True)
    elif not (root / "prepare-logs" / "00.log").is_file():
        raise SystemExit("Experimento sem checkpoint inicial")
    platform = root / "kernel_platform"
    common = platform / "common"
    ksun = platform / "KernelSU-Next"
    logs, tmp = root / "prepare-logs", root / "tmp"
    logs.mkdir(exist_ok=True)
    tmp.mkdir(exist_ok=True)
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    env_file = root / "github-env"
    env_file.touch()
    env = os.environ.copy()
    env.update({
        "GITHUB_WORKSPACE": str(TREES / "workflow"), "GITHUB_ENV": str(env_file),
        "RUNNER_TEMP": str(tmp), "KERNEL_PLATFORM_FOLDER": str(platform),
        "COMMON_KERNEL_FOLDER": str(common), "KSUN_FOLDER": str(ksun),
        "KSU_FOLDER": str(platform / "KernelSU"),
        "SUSFS_FOLDER": str(TREES / "susfs"), "KERNEL_PATCHES_FOLDER": str(TREES / "patches"),
        "ARTIFACTS_FOLDER": str(artifacts), "ANDROID_VER": "android16", "KERNEL_VER": "6.12",
        "TKERNEL_VER": "6.12.38", "SUSFS_KERNEL_BRANCH": "gki-android16-6.12",
        "OP_MODEL": "OP15r", "OP_SOC": "canoe", "OP_BRANCH": "wild/sm8845",
        "OP_OS_VERSION": "A16", "OP_RUST_BUILD": "true", "KSUVER": "33497",
        "OP_HMBIRD": "false", "OP_BBR": "true", "OP_BBR3": "false", "OP_IP_SET": "true",
        "OP_BLACKLIST_MODULES": "kernelsu,oplus_security_guard,oplus_qr_scan,oplus_score,oplus_vip_task,oplus_dns_cache,oplus_network_linkpower_module,oplus_data_module,oplus_secure_harden,oplus_security_keventupload,oplus_secure_guard_new,oplus_secure_guard,coresight_tpda,coresight_tgu,coresight_trace_noc,coresight_cti,coresight_qmi,coresight_dummy,coresight_remote_etm,coresight_tpdm,coresight_uetm,coresight_stm,coresight_tmc_sec,f_fs_ip_log,qti_battery_debug,rdbg,stm_heartbeat,stm_p_ost,stm_core,stm_ftrace,stm_console,spmi_pmic_arb_debug,oplus_network_tuning,oplus_networks_tuning",
    })
    action = (TREES / "workflow/.github/actions/build-kernel/action.yml").read_text()
    steps = ["Apply SUSFS Patches", "Apply Other Patches", "Apply Optimisation Patches",
             "Apply NTSync Patch", "Apply Unicode Fix Patch", "Add Droidspaces support",
             "Apply Fake config.gz patch", "Disable Vendor / Kernel Modules"]
    for line in env_file.read_text().splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            if re.fullmatch(r"[A-Z_][A-Z0-9_]*", key):
                env[key] = value
    for i, name in enumerate(steps):
        if args.resume_from is not None and i < args.resume_from:
            continue
        script = action_script(action, name)
        log = logs / f"{i:02d}.log"
        with log.open("w") as output:
            result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script],
                                    cwd=common, env=env, stdout=output, stderr=subprocess.STDOUT)
        if result.returncode:
            raise SystemExit(f"Falha em {name}, código {result.returncode}. Consulte {log}")
        for line in env_file.read_text().splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                if re.fullmatch(r"[A-Z_][A-Z0-9_]*", key):
                    env[key] = value
        print("Preparado", name, flush=True)
    (common / ".scmversion").touch()
    print("Árvore experimental preparada em", common, flush=True)


if __name__ == "__main__":
    main()
