"""Audit the adapted panel against stock and the pinned community reference."""
import argparse
import hashlib
import json
from pathlib import Path

from build_candidate import FPS, ON, PHY, REFERENCE_SHA256, SWITCH, TIMINGS, TRANSFER, panel_root, require
from fdt_inspect import dtbo_entries, parse_fdt


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def audit(stock, candidate, reference):
    require(sha256(reference) == REFERENCE_SHA256, 'Reference SHA-256 mismatch')
    s, c, r = map(dtbo_entries, (stock, candidate, reference))
    require(len(s) == len(c) == len(r) == 41, 'Unexpected DTBO entry count')
    changed_entries = [i for i in range(41) if s[i][1] != c[i][1]]
    require(changed_entries == [26], 'Unexpected changed entries')
    sn, cn, rn = (parse_fdt(x[26][1]) for x in (s, c, r))
    sp, cp, rp = map(panel_root, (sn, cn, rn))
    require(sp == cp, 'Stock panel path changed')
    added, removed = sorted(cn.keys() - sn.keys()), sorted(sn.keys() - cn.keys())
    require(added == [cp + TIMINGS + '4'] and not removed, 'Unexpected node changes')
    changed = []
    for path in sorted(sn.keys() & cn.keys()):
        keys = sorted(k for k in sn[path].keys() | cn[path].keys() if sn[path].get(k) != cn[path].get(k))
        if keys:
            changed.append({'path': path, 'properties': keys})
    expected = [{'path': cp + TIMINGS + str(i), 'properties': [SWITCH]} for i in range(4)]
    require(changed == expected, 'Unexpected property changes')
    modes = []
    for i, fps in enumerate((60, 90, 120, 144, 165)):
        props = cn[cp + TIMINGS + str(i)]
        require(props == rn[rp + TIMINGS + str(i)], 'Mode differs from reference')
        require(int.from_bytes(props[FPS], 'big') == fps, 'Unexpected framerate')
        modes.append({'hz': fps, 'transfer_us': int.from_bytes(props[TRANSFER], 'big')})
    new = cn[added[0]]
    return {'stock_sha256': sha256(stock), 'candidate_sha256': sha256(candidate),
            'reference_sha256': sha256(reference), 'changed_entries': changed_entries,
            'unchanged_entries': 40, 'added_nodes': added, 'removed_nodes': removed,
            'changed_properties': changed, 'modes_match_reference': modes,
            'new_mode_phy_hex': new[PHY].hex(' '), 'new_mode_on_bytes': len(new[ON]),
            'new_mode_switch_bytes': len(new[SWITCH]), 'hardware_tested': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('stock', 'candidate', 'reference'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--report', type=Path)
    a = p.parse_args()
    result = audit(a.stock.read_bytes(), a.candidate.read_bytes(), a.reference.read_bytes())
    output = json.dumps(result, indent=2) + '\n'
    if a.report:
        with a.report.open('x', encoding='utf-8') as f:
            f.write(output)
    print(output, end='')


if __name__ == '__main__':
    main()
