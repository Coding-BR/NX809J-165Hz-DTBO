"""Independent validation with the system DTC tools. Run in Linux or Docker."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path


def extract(path):
    data = path.read_bytes()
    magic, total, _, table, count, stride, _, _ = struct.unpack_from('>8I', data)
    if magic != 0xd7b7ab1e or total > len(data) or stride < 32:
        raise ValueError('Invalid DTBO')
    entries = []
    for i in range(count):
        size, offset = struct.unpack_from('>II', data, table + i * stride)
        if offset + size > total:
            raise ValueError('Invalid DTBO entry')
        entries.append(data[offset:offset + size])
    return entries


def main():
    p = argparse.ArgumentParser()
    p.add_argument('stock', type=Path)
    p.add_argument('candidate', type=Path)
    a = p.parse_args()
    stock, candidate = extract(a.stock), extract(a.candidate)
    if len(stock) != 41 or len(candidate) != 41:
        raise ValueError('Unexpected entry count')
    changed = [i for i, (x, y) in enumerate(zip(stock, candidate)) if x != y]
    if changed != [26]:
        raise ValueError(f'Unexpected changed entries {changed}')
    with tempfile.TemporaryDirectory() as d:
        dtb = Path(d) / 'entry.dtb'
        for i, data in enumerate(candidate):
            dtb.write_bytes(data)
            subprocess.run(['dtc', '-q', '-I', 'dtb', '-O', 'dts', '-o', '/dev/null', str(dtb)], check=True)
        dtb.write_bytes(candidate[26])
        panel = '/fragment@123/__overlay__/qcom,mdss_dsi_bf375_rm692h5_6p8_magic_dsc_cmd'
        for i, fps in enumerate([60, 90, 120, 144, 165]):
            node = panel + '/qcom,mdss-dsi-display-timings/timing@' + str(i)
            value = subprocess.check_output(['fdtget', '-t', 'u', str(dtb), node, 'qcom,mdss-dsi-panel-framerate'], text=True).strip()
            if int(value) != fps:
                raise ValueError(f'Unexpected framerate {value} in {node}')
        value = subprocess.check_output(['fdtget', '-t', 'u', str(dtb), node, 'qcom,mdss-mdp-transfer-time-us'], text=True).strip()
        if int(value) != 5454:
            raise ValueError(f'Unexpected transfer time {value}')
    print('PASS: DTC decoded all 41 entries. Only entry 26 differs.')
    print('PASS: fdtget confirmed 60/90/120/144/165 Hz and 5454 us for 165 Hz.')


if __name__ == '__main__':
    main()
