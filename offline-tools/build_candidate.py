"""Build an unsigned, offline-only NX809J BF375 magic-panel DTBO candidate.

No device access. The stock DTBO remains untouched. The reference is used to
validate the exact transformation, never as the base image.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct

from fdt_inspect import align4, dtbo_entries, parse_fdt, u32


REFERENCE_SHA256 = 'c44c2091b60f8b9576586aac31fd89485dc5161e1490dbd4f4d8ef6af9637a3b'
PANEL = 'qcom,mdss_dsi_bf375_rm692h5_6p8_magic_dsc_cmd'
TIMINGS = '/qcom,mdss-dsi-display-timings/timing@'
SWITCH = 'qcom,mdss-dsi-timing-switch-command'
ON = 'qcom,mdss-dsi-on-command'
FPS = 'qcom,mdss-dsi-panel-framerate'
PHY = 'qcom,mdss-dsi-panel-phy-timings'
TRANSFER = 'qcom,mdss-mdp-transfer-time-us'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def be32(n):
    return struct.pack('>I', n)


def sequence(dtype, wait, pairs):
    return b''.join(bytes([dtype, 1 if dtype == 0x15 else 0, 0, wait, 0, 0, 2, *pair]) for pair in pairs)


RESTORE_PREFIX = sequence(0x39, 0x40, [(0xfe, 0xd4), (0x14, 0), (0x1c, 1), (0x23, 5), (0x24, 0xaf)])
RESTORE_SUFFIX = sequence(0x39, 0x40, [(0xfe, 0x40), (0x6f, 0x61)])
OSC_PAIRS = [(0xfe, 0x40), (0x6f, 0x4a), (0xfe, 0xd4), (0x14, 0), (0x1c, 0), (0x23, 3), (0x24, 0xe2), (0x14, 0x83)]
OSC_SWITCH = sequence(0x39, 0x40, OSC_PAIRS)
OSC_ON = sequence(0x15, 0, OSC_PAIRS)


def commands(value):
    out, pos = [], 0
    while pos < len(value):
        require(pos + 7 <= len(value), 'Truncated DSI command header')
        end = pos + 7 + int.from_bytes(value[pos + 5:pos + 7], 'big')
        require(end <= len(value), 'Truncated DSI command payload')
        out.append(value[pos:end])
        pos = end
    return out


def restore_switch(value):
    parts = commands(value)
    require(len(parts) > 1, 'Missing final switch command')
    return RESTORE_PREFIX + b''.join(parts[:-1]) + RESTORE_SUFFIX + parts[-1]


def osc_switch(value):
    parts = commands(value)
    require(len(parts) > 1, 'Missing final switch command')
    return b''.join(parts[:-1]) + OSC_SWITCH + parts[-1]


def osc_on(value):
    parts = commands(value)
    require(len(parts) > 7, 'Unexpected on-command layout')
    return b''.join(parts[:-7]) + OSC_ON + b''.join(parts[-7:])


def panel_root(nodes):
    matches = [p for p in nodes if re.fullmatch(r'/fragment@\d+/__overlay__/' + re.escape(PANEL), p)]
    require(len(matches) == 1, 'Expected exactly one BF375 magic panel')
    return matches[0]


def spans(data):
    h = struct.unpack_from('>10I', data)
    st, strings, struct_size = h[2], h[3], h[9]
    names = data[strings:strings + h[8]]
    pos, end = st, st + struct_size
    stack, result = [], {}
    while pos < end:
        start, token = pos, u32(data, pos)
        pos += 4
        if token == 1:
            zero = data.index(0, pos, end)
            name = data[pos:zero].decode('ascii')
            pos = align4(zero + 1)
            stack.append(name)
            path = '/' + '/'.join(stack[1:])
            result[path] = {'start': start, 'name_end': pos, 'props': {}}
        elif token == 2:
            path = '/' + '/'.join(stack[1:])
            result[path]['end'] = pos
            stack.pop()
        elif token == 3:
            size, nameoff = struct.unpack_from('>II', data, pos)
            name = names[nameoff:names.index(0, nameoff)].decode('ascii')
            pos = align4(pos + 8 + size)
            path = '/' + '/'.join(stack[1:])
            result[path]['props'][name] = (start, pos, nameoff)
        elif token == 4:
            pass
        elif token == 9:
            break
        else:
            raise ValueError('Unknown FDT token')
    return result


def prop_record(nameoff, value):
    return struct.pack('>III', 3, len(value), nameoff) + value + b'\0' * (-len(value) % 4)


def edit_region(data, edits, start=0, end=None):
    if end is None:
        end = len(data)
    result, pos = bytearray(), start
    for a, b, replacement in sorted(edits, key=lambda e: (e[0], e[1])):
        require(start <= a <= b <= end and a >= pos, 'Overlapping or out-of-range edits')
        result.extend(data[pos:a])
        result.extend(replacement)
        pos = b
    result.extend(data[pos:end])
    return bytes(result)


def build_fdt(stock, reference):
    sn, rn = parse_fdt(stock), parse_fdt(reference)
    sp, rp = panel_root(sn), panel_root(rn)
    s = [sn[sp + TIMINGS + str(i)] for i in range(4)]
    r = [rn[rp + TIMINGS + str(i)] for i in range(5)]
    for i, expected_fps in enumerate((60, 90, 120, 144)):
        require(s[i].get(FPS) == be32(expected_fps), f'Unexpected stock mode {i}')
        require(s[i].keys() == r[i].keys(), f'Property set differs in mode {i}')
        require(all(s[i][k] == r[i][k] for k in s[i] if k != SWITCH), f'Non-switch properties differ in mode {i}')
        require(restore_switch(s[i][SWITCH]) == r[i][SWITCH], f'Restore sequence differs in mode {i}')
    require(s[3].get('cell-index') == be32(3), 'Unexpected 144 Hz cell index')
    require(s[3].get(TRANSFER) == be32(6235), 'Unexpected 144 Hz transfer time')
    new = dict(s[3])
    new.update({'cell-index': be32(4), FPS: be32(165), PHY: bytes.fromhex('00 29 09 09 1a 18 09 09 09 02 04 00 24 0e'),
                TRANSFER: be32(5454), ON: osc_on(s[3][ON]), SWITCH: osc_switch(s[3][SWITCH])})
    require(new == r[4], 'Derived 165 Hz mode differs from reference')
    loc = spans(stock)
    path3 = sp + TIMINGS + '3'
    require(not any(p.startswith(path3 + '/') for p in sn), 'Unexpected child node in 144 Hz mode')
    require(not any('phandle' in k for k in s[3]), 'Cannot clone a phandle')
    require(not any(p.startswith('/__local_fixups__' + path3) for p in sn), 'Unexpected local fixups')
    require(not any(path3.encode() + b':' in v for v in sn.get('/__fixups__', {}).values()), 'Unexpected external fixups')
    require(not any(path3.encode() + b'\0' in v for v in sn.get('/__symbols__', {}).values()), 'Unexpected timing symbol')
    edits = []
    for i in range(4):
        info = loc[sp + TIMINGS + str(i)]
        a, b, no = info['props'][SWITCH]
        edits.append((a, b, prop_record(no, restore_switch(s[i][SWITCH]))))
    info = loc[path3]
    clone_edits = []
    name_start = info['start'] + 4
    clone_edits.append((name_start, info['name_end'], b'timing@4\0' + b'\0' * 3))
    for key, value in new.items():
        if value != s[3][key]:
            a, b, no = info['props'][key]
            clone_edits.append((a, b, prop_record(no, value)))
    clone = edit_region(stock, clone_edits, info['start'], info['end'])
    edits.append((info['end'], info['end'], clone))
    h = list(struct.unpack_from('>10I', stock))
    st, strings, size_struct = h[2], h[3], h[9]
    require(st + size_struct <= strings, 'Unexpected FDT block order')
    out = bytearray(edit_region(stock, edits))
    delta = len(out) - len(stock)
    h[1] += delta
    h[3] += delta
    h[9] += delta
    struct.pack_into('>10I', out, 0, *h)
    check = parse_fdt(out)
    expected = dict(sn)
    for i in range(4):
        p = sp + TIMINGS + str(i)
        expected[p] = dict(sn[p], **{SWITCH: restore_switch(s[i][SWITCH])})
    expected[sp + TIMINGS + '4'] = new
    require(check == expected, 'FDT semantic verification failed')
    return bytes(out)


def build(stock, reference, entry):
    entries = dtbo_entries(stock)
    refs = dtbo_entries(reference)
    require(0 <= entry < len(entries) and entry < len(refs), 'Entry out of range')
    h = list(struct.unpack_from('>8I', stock))
    require(h[7] == 0 and h[5] == 32, 'Unsupported DTBO table format')
    fields, old = entries[entry]
    new = build_fdt(old, refs[entry][1])
    start = fields[1]
    total = h[1]
    delta = len(new) - len(old)
    out = bytearray(stock[:start] + new + stock[start + len(old):total])
    h[1] += delta
    struct.pack_into('>8I', out, 0, *h)
    for i, (f, _) in enumerate(entries):
        f = list(f)
        if i == entry:
            f[0] = len(new)
        elif f[1] > start:
            f[1] += delta
        struct.pack_into('>8I', out, h[3] + i * h[5], *f)
    result = dtbo_entries(out)
    require(len(result) == len(entries), 'Entry count changed')
    for i, (_, data) in enumerate(result):
        require(data == (new if i == entry else entries[i][1]), f'Unexpected change in entry {i}')
    return bytes(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock', type=Path, required=True)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--entry', type=int, default=26)
    a = p.parse_args()
    require(not a.output.exists() and not a.report.exists(), 'Output or report already exists')
    stock, reference = a.stock.read_bytes(), a.reference.read_bytes()
    require(digest(reference) == REFERENCE_SHA256, 'Reference SHA-256 mismatch')
    result = build(stock, reference, a.entry)
    report = {'status': 'unsigned_offline_candidate_do_not_flash', 'stock_sha256': digest(stock),
              'reference_sha256': digest(reference), 'candidate_sha256': digest(result),
              'entry': a.entry, 'entries_preserved': len(dtbo_entries(result)), 'changed_entries': [a.entry],
              'panel': PANEL, 'modes_hz': [60, 90, 120, 144, 165],
              'checks': ['exact target mode properties match reference baseline', 'DSI restore and 165 Hz commands match reference',
                         'FDT parsed and semantic changes verified', 'all other DTBO entries byte-identical'],
              'limitations': ['No AVB signature or footer is included', 'No hardware test performed',
                              'Locked verified boot may reject modified DTBO', '165 Hz panel operation is unverified']}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.report.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('xb') as f:
        f.write(result)
    with a.report.open('x', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
        f.write('\n')
    print(json.dumps(report, indent=2)
          )


if __name__ == '__main__':
    main()
