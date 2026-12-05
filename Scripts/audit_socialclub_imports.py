#!/usr/bin/env python3
"""Resolve the test DLL's imports against actual bundled PE exports, statically."""
import functools
import hashlib
import json
from pathlib import Path
import struct
from test_wine_export_iat import mapped_pe

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'Reports/local/socialclub-compat-test'
MODULES = ROOT / 'DerivedData/Build/Products/Debug-iphoneos/PCGameRuntime.app/arm64ec-windows'


def cstring(image, offset):
    if not 0 <= offset < len(image):
        raise ValueError('String outside image')
    end = image.find(0, offset, min(len(image), offset + 1024))
    if end < 0:
        raise ValueError('Unterminated export')
    return image[offset:end].decode('ascii')


def apisets(path):
    raw = path.read_bytes()
    pe = struct.unpack_from('<I', raw, 0x3c)[0]
    sections = pe + 24 + struct.unpack_from('<H', raw, pe + 20)[0]
    image = mapped_pe(path)[0]
    for index in range(struct.unpack_from('<H', raw, pe + 6)[0]):
        entry = sections + index * 40
        if raw[entry:entry + 8].rstrip(b'\0') != b'.apiset':
            continue
        start = struct.unpack_from('<I', raw, entry + 12)[0]
        version, size, flags, count, entries, hashes, factor = struct.unpack_from('<7I', image, start)
        if version != 6 or size > len(image) - start or count > 10000:
            raise ValueError('Unexpected API-set schema')
        schema = image[start:start + size]
        def wide(offset, length):
            if offset > size or length > size - offset:
                raise ValueError('API-set string outside schema')
            return schema[offset:offset + length].decode('utf-16le').lower()
        result = {}
        for index in range(count):
            flags, name, name_length, hashed_length, values, value_count = struct.unpack_from('<6I', schema, entries + index * 24)
            for value in range(value_count):
                flags, alias, alias_length, target, target_length = struct.unpack_from('<5I', schema, values + value * 20)
                if alias_length == 0:
                    result[wide(name, name_length) + '.dll'] = wide(target, target_length)
        return result
    raise ValueError('API-set section missing')


def main():
    aliases = apisets(MODULES / 'apisetschema.dll')
    audited = {}
    @functools.cache
    def exports(module):
        path = MODULES / module
        image, directories, base, machine = mapped_pe(path)
        start, size = directories[0]
        ordinal_base, count, name_count, functions, names, ordinals = struct.unpack_from('<6I', image, start + 16)
        result = {}
        def target(index):
            if index >= count:
                raise ValueError('Export ordinal outside table')
            rva = struct.unpack_from('<I', image, functions + index * 4)[0]
            if not rva:
                return None
            return cstring(image, rva) if start <= rva < start + size else rva
        for index in range(count):
            result['#' + str(ordinal_base + index)] = target(index)
        for index in range(name_count):
            name = cstring(image, struct.unpack_from('<I', image, names + index * 4)[0])
            ordinal = struct.unpack_from('<H', image, ordinals + index * 2)[0]
            result[name] = target(ordinal)
        audited[module] = hashlib.sha256(path.read_bytes()).hexdigest()
        return result
    def resolve(module, symbol, chain=()):
        module = module.lower()
        if not module.endswith('.dll'):
            module += '.dll'
        module = aliases.get(module, module)
        step = module + '!' + symbol
        if step in chain or len(chain) >= 20:
            raise ValueError('Forwarder cycle: ' + step)
        value = exports(module).get(symbol)
        if value is None:
            raise ValueError('Missing export: ' + step)
        chain += (step,)
        if isinstance(value, str):
            forward_module, forward_symbol = value.rsplit('.', 1)
            return resolve(forward_module, forward_symbol, chain)
        return list(chain)
    pe = json.loads((OUT / 'pe.json').read_text())
    rows, failures = [], []
    for item in pe['imports']:
        symbol = '#' + str(item['ordinal']) if item.get('ordinal') is not None else item['symbol']
        try:
            rows.append({'library': item['library'], 'symbol': symbol,
                         'resolvedChain': resolve(item['library'], symbol)})
        except (OSError, ValueError, struct.error) as error:
            failures.append({'library': item['library'], 'symbol': symbol, 'error': str(error)})
    report = {'status': 'STATIC_IMPORTS_PASS' if not failures else 'STATIC_IMPORTS_FAIL',
              'dllSHA256': hashlib.sha256((OUT / 'socialclub.dll').read_bytes()).hexdigest(),
              'apiSetSchemaSHA256': hashlib.sha256((MODULES / 'apisetschema.dll').read_bytes()).hexdigest(),
              'bundleModulesSHA256': audited, 'checkedCount': len(rows), 'failures': failures,
              'resolvedImports': rows, 'executed': False, 'activationFixed': False,
              'scope': 'Export presence and forwarder resolution; does not prove API behavior or gameplay'}
    (OUT / 'import-audit.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], 'resolved', len(rows), 'missing', len(failures))
    if failures:
        print(json.dumps(failures, indent=2))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
