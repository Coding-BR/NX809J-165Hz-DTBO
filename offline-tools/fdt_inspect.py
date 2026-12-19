"""Read-only Android DTBO/FDT inspection. Python 3, standard library only."""
from pathlib import Path
import struct
import argparse
import re
import hashlib


def u32(data, offset):
    return struct.unpack_from('>I', data, offset)[0]


def align4(n):
    return (n + 3) & ~3


def dtbo_entries(data):
    magic, total, header, table, count, stride, page, version = struct.unpack_from('>8I', data)
    if magic != 0xd7b7ab1e or header < 32 or stride < 32 or total > len(data) or table + count * stride > total:
        raise ValueError('Invalid DTBO header')
    entries = []
    for i in range(count):
        fields = struct.unpack_from('>8I', data, table + i * stride)
        size, start = fields[:2]
        if start + size > total:
            raise ValueError(f'Entry {i} out of bounds')
        entries.append((fields, data[start:start + size]))
    return entries


def parse_fdt(data):
    h = struct.unpack_from('>10I', data)
    magic, total, st, strings, reserve, version, last, cpu, strings_size, struct_size = h
    if magic != 0xd00dfeed or total > len(data) or st + struct_size > total or strings + strings_size > total:
        raise ValueError('Invalid FDT header')
    names = data[strings:strings + strings_size]
    pos, end = st, st + struct_size
    stack, nodes = [], {}
    while pos < end:
        token = u32(data, pos)
        pos += 4
        if token == 1:
            zero = data.index(0, pos, end)
            name = data[pos:zero].decode('ascii', 'surrogateescape')
            pos = align4(zero + 1)
            stack.append(name)
            path = '/' + '/'.join(stack[1:])
            if path in nodes:
                raise ValueError('Duplicate node ' + path)
            nodes[path] = {}
        elif token == 2:
            if not stack:
                raise ValueError('Unbalanced node')
            stack.pop()
        elif token == 3:
            size, nameoff = struct.unpack_from('>II', data, pos)
            pos += 8
            if not stack or nameoff >= len(names) or pos + size > end:
                raise ValueError('Invalid property')
            name = names[nameoff:names.index(0, nameoff)].decode('ascii', 'surrogateescape')
            path = '/' + '/'.join(stack[1:])
            if name in nodes[path]:
                raise ValueError('Duplicate property ' + name)
            nodes[path][name] = data[pos:pos + size]
            pos = align4(pos + size)
        elif token == 4:
            pass
        elif token == 9:
            if stack:
                raise ValueError('Unclosed node')
            return nodes
        else:
            raise ValueError(f'Unknown token {token} at {pos - 4}')
    raise ValueError('Missing FDT end')


def describe(value):
    if not value:
        return '<empty>'
    if len(value) <= 24 and all(32 <= c < 127 or c == 0 for c in value):
        return repr(value.decode('ascii'))
    if len(value) <= 32:
        return value.hex(' ')
    return f'{len(value)} bytes sha256={hashlib.sha256(value).hexdigest()[:12]} {value[:20].hex(" ")}'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('stock', type=Path)
    p.add_argument('reference', type=Path)
    p.add_argument('--entry', type=int, default=26)
    p.add_argument('--pattern', default='bf375|rm692h5')
    p.add_argument('--output', type=Path)
    a = p.parse_args()
    s = parse_fdt(dtbo_entries(a.stock.read_bytes())[a.entry][1])
    r = parse_fdt(dtbo_entries(a.reference.read_bytes())[a.entry][1])
    pat = re.compile(a.pattern, re.I)
    matches = [path for path in s.keys() | r.keys() if pat.search(path) or any(pat.search(v.decode('ascii', 'ignore')) for v in list(s.get(path, {}).values()) + list(r.get(path, {}).values()))]
    lines = [f'Stock nodes: {len(s)}, reference nodes: {len(r)}', 'Matching nodes:']
    lines.extend(sorted(matches))
    roots = sorted(matches, key=len)
    roots = [x for x in roots if not any(x.startswith(y + '/') for y in roots if y != x)]
    for path in sorted(s.keys() | r.keys()):
        if not any(path == root or path.startswith(root + '/') for root in roots):
            continue
        sp, rp = s.get(path, {}), r.get(path, {})
        diffs = [k for k in sp.keys() | rp.keys() if sp.get(k) != rp.get(k)]
        if not diffs and path in s and path in r:
            continue
        lines.append('\n' + path + (' [NEW]' if path not in s else ' [REMOVED]' if path not in r else ''))
        for k in sorted(diffs):
            lines.append(f'  {k}: {describe(sp[k]) if k in sp else "<absent>"} -> {describe(rp[k]) if k in rp else "<absent>"}')
    result = '\n'.join(lines) + '\n'
    if a.output:
        a.output.write_text(result, encoding='utf-8')
    else:
        print(result)


if __name__ == '__main__':
    main()
