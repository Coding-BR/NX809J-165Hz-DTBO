#!/usr/bin/env python3
"""Capture bounded stock display diagnostics over ADB."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys

SCRIPT = Path(__file__).with_name("capture-stock-display-path.sh")
PACKAGE = "org.nx809j.displaylab.probe"
EVENTS = {"connector", "valid", "find", "validate", "set", "switch", "post",
          "find_ret", "validate_ret", "set_ret"}


def parse_capture(output: str) -> list[dict]:
    stages = []
    current = None
    for line in output.splitlines():
        if match := re.fullmatch(r"ETAPA (\d+) Hz", line):
            current = {"requested_hz": int(match[1]), "sf_reported_hz": [], "events": {}, "mode_arguments_hz": {}}
            stages.append(current)
        elif current is not None:
            if match := re.fullmatch(r"active_sf_hz=([\d.]+|unknown)", line):
                current["sf_reported_hz"].append(
                    float(match[1]) if match[1] != "unknown" else None)
            elif match := re.fullmatch(r"oem_result_hz=(\d+|null)", line):
                current["oem_result_hz"] = int(match[1]) if match[1] != "null" else None
            elif match := re.fullmatch(r"(\w+) calls=(\d+) negative=(\d+) reported=(\d+)", line):
                if match[1] in EVENTS:
                    current["events"][match[1]] = {
                        "calls": int(match[2]), "negative_returns": int(match[3]),
                        "reported_returns": int(match[4])}
            elif match := re.fullmatch(r"mode (find|validate|set) hz=(\d+) calls=(\d+)", line):
                current["mode_arguments_hz"].setdefault(match[1], {})[match[2]] = int(match[3])
            elif match := re.search(r"entries-in-buffer/entries-written:\s*(\d+)/(\d+)", line):
                current["trace_entries"] = int(match[1])
                current["trace_entries_written"] = int(match[2])
    return stages


def adb_text(adb: list[str], *args: str) -> str:
    result = subprocess.run(adb + list(args), capture_output=True, timeout=30)
    if result.returncode:
        raise RuntimeError("Comando ADB falhou")
    return result.stdout.decode("utf-8", errors="replace").strip()


@contextmanager
def temporary_activity(adb: list[str], apk: Path | None):
    if apk is None:
        yield
        return
    if adb_text(adb, "shell", "-T", "getprop", "ro.product.device") != "NX809J":
        raise ValueError("O aparelho não é um NX809J")
    if adb_text(adb, "shell", "-T", "id", "-u") != "0":
        raise ValueError("O diagnóstico requer uma sessão ADB root")
    if f"package:{PACKAGE}" in adb_text(adb, "shell", "-T", "pm", "list", "packages", PACKAGE).splitlines():
        raise ValueError("O pacote de teste já existe. Instalação cancelada")
    sdk = os.environ.get("ANDROID_HOME") or str(Path(os.environ["LOCALAPPDATA"]) / "Android/Sdk")
    aapt = Path(sdk) / "build-tools/36.0.0" / ("aapt2.exe" if os.name == "nt" else "aapt2")
    info = subprocess.run([str(aapt), "dump", "badging", str(apk)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", check=True).stdout
    if not re.search(r"^package: name='" + re.escape(PACKAGE) + r"'", info, re.MULTILINE):
        raise ValueError("O APK não corresponde ao pacote de teste")
    installed = adb_text(adb, "install", "--no-streaming", str(apk))
    if "Success" not in installed:
        raise RuntimeError("Falha ao instalar o APK temporário")
    try:
        yield
    finally:
        subprocess.run(adb + ["shell", "-T", "am", "force-stop", PACKAGE],
                       capture_output=True, timeout=30)
        result = adb_text(adb, "uninstall", PACKAGE)
        if ("Success" not in result or
                f"package:{PACKAGE}" in adb_text(adb, "shell", "-T", "pm", "list", "packages", PACKAGE).splitlines()):
            raise RuntimeError("Não foi possível confirmar a remoção do APK temporário")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true",
                        help="Solicita modos stock temporariamente e restaura o estado")
    method = parser.add_mutually_exclusive_group()
    method.add_argument("--settings", action="store_true",
                        help="Usa taxas mínima e máxima se ainda não configuradas")
    method.add_argument("--oem", action="store_true",
                        help="Seleciona temporariamente os modos originais do sistema REDMAGIC")
    method.add_argument("--activity-apk", type=Path,
                        help="Instala e remove a atividade de teste construída pelo projeto")
    parser.add_argument("--serial", help="Serial ADB quando houver mais de um aparelho")
    parser.add_argument("--output", type=Path, help="Novo arquivo JSON para a captura")
    args = parser.parse_args()
    if (args.settings or args.oem or args.activity_apk) and not args.capture:
        parser.error("O método selecionado requer --capture")
    if args.output and args.output.exists():
        print("O arquivo de saída já existe", file=sys.stderr)
        return 2
    adb = ["adb"] + (["-s", args.serial] if args.serial else [])
    mode = ("capture-activity" if args.activity_apk else "capture-oem" if args.oem
            else "capture-settings" if args.settings else "capture") if args.capture else "preflight"
    try:
        with temporary_activity(adb, args.activity_apk):
            result = subprocess.run(adb + ["shell", "-T", "sh", "-s", "--", mode],
                                    input=SCRIPT.read_bytes(), capture_output=True, timeout=120)
        output = result.stdout.decode("utf-8", errors="replace")
        errors = result.stderr.decode("utf-8", errors="replace")
        print(output, end="")
        if errors:
            print(errors, file=sys.stderr, end="")
        restored = (("Atividade encerrada" if args.activity_apk else "Modo OEM restaurado"
                     if args.oem else "Configurações restauradas" if args.settings
                     else "Preferência restaurada")
                    in output) if args.capture else None
        stages = parse_capture(output)
        success = result.returncode == 0 and "AVISO:" not in output and (
            not args.capture or (restored and len(stages) == 4 and
                                 all(set(s["events"]) == EVENTS for s in stages)))
        if args.output and success and args.capture:
            report = {"capture_completed": True, "original_state_restored": restored,
                      "mode": {"capture-activity": "stock_activity",
                               "capture-settings": "stock_settings",
                               "capture-oem": "stock_oem",
                               "capture": "stock_preference"}[mode], "stages": stages,
                      "note": "SurfaceFlinger relata a taxa configurada. As chamadas podem incluir atividade concorrente. A cadência física não foi medida."}
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                json.dump(report, stream, indent=2, ensure_ascii=False)
                stream.write("\n")
        return 0 if success else 1
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Falha no ADB ou na captura. Confira o estado do aparelho. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
