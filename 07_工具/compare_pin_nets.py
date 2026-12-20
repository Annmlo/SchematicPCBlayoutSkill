"""Compare normalized connected-pin CSV files without editing EDA data."""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

def read_nets(path):
    nets, pins = {}, {}
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = csv.reader(f, strict=True)
        if next(rows, None) != ['net', 'ref', 'pin']:
            raise ValueError(f'{path}: expected net,ref,pin')
        for row in rows:
            if len(row) != 3 or not all(s.strip() for s in row):
                raise ValueError(f'{path}:{rows.line_num}: invalid row')
            net, ref, pin = (s.strip() for s in row)
            key = ref, pin
            if key in pins:
                raise ValueError(f'{path}:{rows.line_num}: duplicate {key} in {pins[key]} and {net}')
            pins[key] = net
            nets.setdefault(net, set()).add(key)
    if not pins:
        raise ValueError(f'{path}: no pins')
    return nets

def normalize(nets, pattern):
    out = {}
    for name, pins in nets.items():
        label = ('anonymous', tuple(sorted(pins))) if pattern and pattern.fullmatch(name) else ('named', name)
        for pin in pins:
            out[pin] = (label, name)
    return out

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('expected', type=Path)
    p.add_argument('actual', type=Path)
    p.add_argument('--anonymous', help='full regex for generated names only')
    args = p.parse_args()
    try:
        pattern = re.compile(args.anonymous) if args.anonymous else None
        a, b = [normalize(read_nets(x), pattern) for x in (args.expected, args.actual)]
    except (OSError, ValueError, csv.Error, re.error) as exc:
        print('UNKNOWN', exc, file=sys.stderr)
        return 2
    changes = []
    for ref, pin in sorted(a.keys() | b.keys()):
        left, right = [m.get((ref, pin), (None, None)) for m in (a, b)]
        if left[0] != right[0]:
            changes.append(dict(ref=ref, pin=pin, expected=left[1], actual=right[1]))
    print(json.dumps(dict(status='FAIL' if changes else 'PASS', expected_pins=len(a),
                          actual_pins=len(b), differences=changes), ensure_ascii=False, indent=2))
    return int(bool(changes))

if __name__ == '__main__':
    sys.exit(main())
