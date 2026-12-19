"""Compare DTBO payloads against a VBMeta hash descriptor. No device access."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def hash_descriptor(vbmeta, partition):
    if len(vbmeta) < 256 or vbmeta[:4] != b'AVB0':
        raise ValueError('Invalid VBMeta header')
    u64 = lambda pos: struct.unpack_from('>Q', vbmeta, pos)[0]
    start = 256 + u64(12) + u64(96)
    end = start + u64(104)
    if end > len(vbmeta):
        raise ValueError('Invalid descriptor range')
    pos = start
    matches = []
    while pos < end:
        if pos + 16 > end:
            raise ValueError('Truncated descriptor')
        tag, size = struct.unpack_from('>QQ', vbmeta, pos)
        next_pos = pos + 16 + size
        if next_pos > end or size % 8:
            raise ValueError('Invalid descriptor length')
        if tag == 2:
            if pos + 132 > next_pos:
                raise ValueError('Truncated hash descriptor')
            image_size = struct.unpack_from('>Q', vbmeta, pos + 16)[0]
            algorithm = vbmeta[pos + 24:pos + 56].split(b'\0')[0].decode('ascii')
            name_len, salt_len, digest_len, flags = struct.unpack_from('>IIII', vbmeta, pos + 56)
            data_start = pos + 132
            if data_start + name_len + salt_len + digest_len > next_pos:
                raise ValueError('Invalid hash descriptor fields')
            name = vbmeta[data_start:data_start + name_len].decode('utf-8')
            salt_start = data_start + name_len
            salt = vbmeta[salt_start:salt_start + salt_len]
            expected = vbmeta[salt_start + salt_len:salt_start + salt_len + digest_len]
            if name == partition:
                matches.append((image_size, algorithm, salt, expected, flags))
        pos = next_pos
    if len(matches) != 1:
        raise ValueError('Expected one matching hash descriptor')
    return matches[0]


def matches(path, descriptor):
    size, algorithm, salt, expected, _ = descriptor
    data = path.read_bytes()
    return len(data) >= size and bool(expected) and hashlib.new(algorithm, salt + data[:size]).digest() == expected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--vbmeta', type=Path, required=True)
    p.add_argument('--stock', type=Path, required=True)
    p.add_argument('--candidate', type=Path, required=True)
    p.add_argument('--partition', default='dtbo')
    p.add_argument('--report', type=Path)
    a = p.parse_args()
    descriptor = hash_descriptor(a.vbmeta.read_bytes(), a.partition)
    result = {'partition': a.partition, 'image_size': descriptor[0], 'algorithm': descriptor[1],
              'stock_matches': matches(a.stock, descriptor), 'candidate_matches': matches(a.candidate, descriptor),
              'note': 'This compares the hash descriptor only. It does not verify the VBMeta signature or device trust policy.'}
    if a.report:
        with a.report.open('x', encoding='utf-8') as f:
            json.dump(result, f, indent=2)
            f.write('\n')
    print(json.dumps(result, indent=2))
    return 0 if result['stock_matches'] and result['candidate_matches'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
