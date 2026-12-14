#!/usr/bin/env python3
"""Read-only HWH inspection; optionally compare saved PYNQ runtime addresses."""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def number(value):
    if isinstance(value, int):
        return value
    return int(value, 0)


def inspect(path, owner=None, manager=None):
    root = ET.parse(path).getroot()
    info = root.find('SYSTEMINFO')
    modules = {m.get('INSTANCE'): m for m in root.iter('MODULE')}
    external = {p.get('NAME') for p in root.findall('./EXTERNALINTERFACES/BUSINTERFACE')}
    regions, errors, seen = [], [], set()
    for module in root.iter('MODULE'):
        if owner and module.get('INSTANCE') != owner:
            continue
        for region in module.iter('MEMRANGE'):
            if manager and region.get('MASTERBUSINTERFACE') != manager:
                continue
            if region.get('MEMTYPE') not in ('REGISTER', 'MEMORY'):
                continue
            try:
                low = int(region.get('BASEVALUE'), 16)
                high = int(region.get('HIGHVALUE'), 16)
                if high < low:
                    raise ValueError('negative address range')
            except (ValueError, TypeError) as exc:
                errors.append('Invalid region for ' + str(region.get('INSTANCE')) + ': ' + str(exc))
                continue
            target = region.get('INSTANCE')
            block = modules.get(target)
            fullpath = (block.get('FULLNAME') or target).lstrip('/') if block is not None else target
            item = {
                'owner': module.get('INSTANCE'),
                'manager': region.get('MASTERBUSINTERFACE'),
                'instance': target,
                'fullpath': fullpath,
                'interfaces': (region.get('SLAVEBUSINTERFACE') or '').split(':'),
                'memtype': region.get('MEMTYPE'),
                'base': low,
                'range': high - low + 1,
            }
            key = json.dumps(item, sort_keys=True)
            if key not in seen:
                seen.add(key)
                regions.append(item)
    return {
        'identity': dict(info.attrib) if info is not None else {},
        'ip_external_name_collisions': sorted(set(modules).intersection(external)),
        'regions': regions,
        'errors': errors,
    }


def compare(report, data):
    if 'ip_dict' in data:
        runtime = dict(data['ip_dict'])
        runtime.update(data.get('mem_dict', {}))
    else:
        runtime = data
    if not isinstance(runtime, dict):
        raise ValueError('Runtime data must be a dictionary')
    checked, mismatches, ambiguous = [], [], []
    for name, entry in runtime.items():
        if not isinstance(entry, dict) or entry.get('phys_addr') is None:
            continue
        targets = [r for r in report['regions'] if name in (r['instance'], r['fullpath'])]
        if not targets:
            continue
        bounds = {(r['base'], r['range']) for r in targets}
        if len(bounds) != 1:
            ambiguous.append(name)
            continue
        expected_base, expected_range = next(iter(bounds))
        try:
            actual = (number(entry['phys_addr']), number(entry['addr_range']))
        except (KeyError, TypeError, ValueError):
            mismatches.append({'name': name, 'reason': 'Invalid runtime address/range'})
            continue
        checked.append(name)
        if actual != (expected_base, expected_range):
            mismatches.append({'name': name, 'expected': [expected_base, expected_range], 'actual': list(actual)})
    if not checked:
        report['errors'].append('No unambiguous runtime regions compared; not a runtime validation')
    report['runtime_comparison'] = {
        'checked': checked, 'mismatches': mismatches, 'ambiguous': ambiguous,
        'note': 'Unlisted regions and physical hardware operation remain unverified',
    }
    return bool(mismatches or ambiguous or not checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('hwh', type=Path)
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--owner', help='Limit HWH memory-map owner instance')
    parser.add_argument('--manager', help='Limit HWH master bus interface')
    parser.add_argument('--fail-on-collision', action='store_true')
    args = parser.parse_args()
    try:
        report = inspect(args.hwh, args.owner, args.manager)
        failed = bool(report['errors'])
        if args.runtime:
            failed |= compare(report, json.loads(args.runtime.read_text()))
        if args.fail_on_collision and report['ip_external_name_collisions']:
            failed = True
        report['inspection_only'] = args.runtime is None
        print(json.dumps(report, indent=2))
        return 1 if failed else 0
    except (OSError, ET.ParseError, ValueError, TypeError) as exc:
        print(json.dumps({'error': str(exc)}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
