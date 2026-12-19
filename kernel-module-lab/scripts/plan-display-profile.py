#!/usr/bin/env python3
"""Summarize the audited panel profile for offline engineering review."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location("profile_verifier",
                                             Path(__file__).with_name("verify-panel-profile.py"))
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)

PREFIX = "qcom,mdss-dsi-"


def scalar(properties: dict[str, bytes], name: str) -> int:
    value = properties[PREFIX + name]
    if len(value) != 4:
        raise ValueError(f"Esperado u32 em {name}")
    return int.from_bytes(value, "big")


def plan(profile: dict) -> dict:
    checked = verifier.verify(profile)
    props = {key: verifier.decode_property(value)
             for key, value in profile["mode_165"]["properties"].items()}
    width = scalar(props, "panel-width")
    height = scalar(props, "panel-height")
    h = [scalar(props, name) for name in
         ("h-front-porch", "h-back-porch", "h-pulse-width", "h-left-border", "h-right-border")]
    v = [scalar(props, name) for name in
         ("v-front-porch", "v-back-porch", "v-pulse-width", "v-top-border", "v-bottom-border")]
    if not width or not height:
        raise ValueError("Dimensões inválidas")
    hz = scalar(props, "panel-framerate")
    command_counts = {}
    for name in ("on-command", "timing-switch-command", "off-command"):
        command_counts[name] = len(verifier.commands(props[PREFIX + name]))
    restore_counts = {
        hz_key: len(verifier.commands(verifier.decode_property(value)))
        for hz_key, value in profile["restore_switch_commands"].items()
    }
    return {
        "panel": profile["panel"],
        "source_hashes": profile["source_hashes"],
        "profile_properties": checked["properties"],
        "nominal_hz": hz,
        "active_width": width,
        "active_height": height,
        "horizontal_components": dict(zip(
            ("front_porch", "back_porch", "pulse", "left_border", "right_border"), h)),
        "vertical_components": dict(zip(
            ("front_porch", "back_porch", "pulse", "top_border", "bottom_border"), v)),
        "horizontal_sum": width + sum(h),
        "vertical_sum": height + sum(v),
        "nominal_pixel_rate_hz_arithmetic": (width + sum(h)) * (height + sum(v)) * hz,
        "mdp_transfer_us": checked["transfer_us"],
        "command_counts": command_counts,
        "restore_command_counts": restore_counts,
        "hardware_validated": False,
        "runtime_injection_implemented": False,
        "note": "As somas são aritméticas dos campos do perfil. A taxa calculada não valida clocks, DSC, PHY ou comandos.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = plan(json.loads(args.profile.read_text(encoding="utf-8")))
        output = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            args.output.write_text(output, encoding="utf-8")
        print(output, end="")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Perfil inválido: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
