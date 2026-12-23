#!/usr/bin/env python3
"""Generate the modeled supported-locale name/flag table, not an NLS engine."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if sha(args.inventory) != '69c6038515d84ded4c3322086ae89dd87b4e85840227779b1827129cae57d7aa':
        raise ValueError('Review a changed inventory before generating')
    inventory = json.loads(args.inventory.read_text())
    if inventory['status'] != 'EXISTING_LOCALE_DATA_INVENTORIED_NOT_RUNTIME_OR_WINDOWS_OR_GAMEPLAY_QUALIFICATION':
        raise ValueError('Reviewed inventory required')
    for name, digest in inventory['sourceSHA256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Inventory input changed: ' + name)
    records = inventory['records']
    if len(records) != 1001 or inventory['enumerationEntries'] != len(records):
        raise ValueError('Review a changed supported locale set before generating')
    seen = set()
    for row in records:
        name = row['name']
        if name in seen or not name.isascii() or len(name) >= 85 or any(not (c.isalnum() or c in '-_') for c in name) or row['flags'] not in (4, 17, 33):
            raise ValueError('Invalid modeled locale record')
        seen.add(name)
    text = ('/* Generated locale-name/flag DATA, not copied Wine execution code.\n'
            ' * Input inventory SHA-256: ' + sha(args.inventory) + '\n'
            ' * Existing Wine-generated locale.nls and Unicode/CLDR provenance:\n'
            ' * see ThirdParty/licenses/jsnow-locale-data/NOTICE.md and licenses.\n'
            ' * Models this runtime set, not every Windows installation. */\n'
            'typedef struct { const char *name;uint32_t flags; } JNLocaleRecord;\n'
            'static const JNLocaleRecord jn_locale_records[]={\n')
    text += ''.join('    {' + json.dumps(row['name']) + ',' + str(row['flags']) + '},\n' for row in records)
    text += '};\n#define JN_LOCALE_COUNT (sizeof(jn_locale_records)/sizeof(jn_locale_records[0]))\n'
    with args.output.open('x') as stream:
        stream.write(text)
    print(json.dumps({'entries': len(records), 'tableSHA256': sha(args.output)}))


if __name__ == '__main__':
    main()
