# SPDX-License-Identifier: GPL-3.0-or-later
"""Advance readable title definitions using verified, possibly incomplete ranges.

This is a preparation scheduler, not an implementation of GTA's engine. Missing
bytes generate bounded requests; unavailable formats remain explicit. In
particular, an older readable definition never substitutes for a protected
update. No protected payloads, scripts, keys or native code are executed here.
"""
from collections import Counter, deque
from dataclasses import asdict
import hashlib
from pathlib import PurePosixPath

from gameplay_sources import CANDIDATE_SUFFIXES, MAX_TOTAL_BYTES, MAX_XML_BYTES, parse_gameplay_definition
from pso_definition import UnsupportedPSO
from rpf_archive import Archive, UnsupportedRPF, require


def definition_namespace(archive, entry):
    """Comparable candidate paths, not an assertion about mounted load order."""
    if archive == 'common.rpf':
        return 'common/' + entry
    if archive == 'x64a.rpf':
        return 'x64/' + entry
    if archive in ('update/update.rpf', 'update/update2.rpf') and entry.startswith(('common/', 'x64/')):
        return entry
    return None


def advance_sources(source, paths, missing_type, *, decode=None,
                    maximum_archives=256, maximum_payload_bytes=MAX_TOTAL_BYTES,
                    traverse_nested=False):
    """Perform every currently possible decode, returning the next read batch.

    source.read must raise missing_type(path, offset, length) rather than fill
    absent bytes. decode can persist/reuse source-bound parsed documents and
    return a compact reference. An output document proves decoded data only.
    """
    require(type(maximum_archives) is int and 1 <= maximum_archives <= 256,
            'preparation-archive-limit')
    require(type(maximum_payload_bytes) is int and 0 <= maximum_payload_bytes <= MAX_TOTAL_BYTES,
            'preparation-payload-limit')
    files = {f['path']: f for f in source.manifest['files']}
    require(bool(paths) and len(paths) == len(set(paths)) and all(p in files for p in paths),
            'preparation-source-selection')
    pending = deque((p, 0, files[p]['size'], p, 0) for p in paths)
    archives, definitions, missing = [], [], set()
    charged = 0
    while pending and len(archives) < maximum_archives:
        path, base, size, label, depth = pending.popleft()
        row = dict(source=path, archive=label, offset=base, bytes=size)
        archives.append(row)
        try:
            archive = Archive(lambda o, n: source.read(path, base + o, n), size).inspect()
        except missing_type as needed:
            row.update(status='NEEDS_SOURCE_RANGE', needed=asdict(needed)); missing.add(needed)
            continue
        except UnsupportedRPF as error:
            row.update(status='UNSUPPORTED_DIRECTORY', error=str(error), facts=error.facts)
            continue
        except (ValueError, UnicodeError) as error:
            row.update(status='REJECTED_DIRECTORY', error=str(error))
            continue
        row.update(status='DIRECTORY_READ', entries=len(archive.entries), encoding=archive.encoding)
        for entry in archive.entries:
            if entry.kind == 'directory':
                continue
            if entry.name.lower().endswith('.rpf'):
                if not traverse_nested:
                    row.setdefault('deferredNested', []).append(entry.path)
                elif entry.kind != 'binary' or entry.encrypted or entry.compressed or depth >= 5:
                    row.setdefault('unavailableNested', []).append(dict(path=entry.path,
                        encrypted=entry.encrypted, compressed=entry.compressed, depth=depth))
                else:
                    pending.append((path, base + entry.offset, entry.output_bytes,
                                    label + '/' + entry.path, depth + 1))
            if PurePosixPath(entry.path).suffix.lower() not in CANDIDATE_SUFFIXES:
                continue
            item = dict(source=path, archive=label, path=entry.path,
                        sourceOffset=base + entry.offset, storedBytes=entry.stored_bytes,
                        outputBytes=entry.output_bytes, encrypted=entry.encrypted,
                        namespaceCandidate=definition_namespace(label, entry.path))
            definitions.append(item)
            if entry.encrypted:
                item['status'] = 'ENCRYPTED_PAYLOAD'
            elif entry.name.lower().endswith('.ysc'):
                item['status'] = 'SCRIPT_RUNTIME_REQUIRED'
            elif entry.kind != 'binary':
                item['status'] = 'BINARY_METADATA_READER_REQUIRED'
            elif max(entry.output_bytes, entry.stored_bytes) > MAX_XML_BYTES:
                item['status'] = 'DOCUMENT_SIZE_LIMIT'
            elif max(entry.output_bytes, entry.stored_bytes) > maximum_payload_bytes - charged:
                item['status'] = 'TOTAL_PAYLOAD_LIMIT'
            else:
                charged += max(entry.output_bytes, entry.stored_bytes)
                try:
                    raw = archive.binary(entry, limit=MAX_XML_BYTES)
                    item['payloadSHA256'] = hashlib.sha256(raw).hexdigest()
                    document = decode(raw) if decode else parse_gameplay_definition(raw)
                    item['document'] = document
                    if document['format'] == 'PSO':
                        item['status'] = ('PSO_DEFINITION_RETRIEVED' if document['decodeComplete']
                                          else 'PSO_DEFINITION_PARTIAL')
                    else:
                        item['status'] = 'XML_DEFINITION_RETRIEVED'
                except missing_type as needed:
                    item.update(status='NEEDS_SOURCE_RANGE', needed=asdict(needed)); missing.add(needed)
                except UnsupportedPSO as error:
                    item.update(status='BINARY_METADATA_READER_REQUIRED', error=str(error))
                except (ValueError, UnsupportedRPF) as error:
                    limit = str(error) in ('pso-array-value-limit', 'pso-value-complexity-limit',
                                           'pso-schema-record-limit')
                    item.update(status='DEFINITION_COMPLEXITY_LIMIT' if limit else 'INVALID_DEFINITION',
                                error=str(error))
    # Union overlapping/adjacent missing intervals, then bound each request and
    # the whole batch. Never manufacture bytes from gaps or request past EOF.
    spans = []
    for need in sorted(missing, key=lambda r: (r.path, r.offset, r.length)):
        require(need.path in files and type(need.offset) is int and type(need.length) is int
                and need.offset >= 0 and need.length > 0
                and need.offset + need.length <= files[need.path]['size'], 'preparation-missing-range')
        if spans and spans[-1][0] == need.path and need.offset <= spans[-1][2]:
            spans[-1][2] = max(spans[-1][2], need.offset + need.length)
        else:
            spans.append([need.path, need.offset, need.offset + need.length])
    requests, total = [], 0
    for path, begin, end in spans:
        while begin < end and len(requests) < 128 and total < MAX_TOTAL_BYTES:
            length = min(end - begin, 8 * 1_048_576, MAX_TOTAL_BYTES - total)
            rid = 'r-' + hashlib.sha256(f'{path}:{begin}:{length}'.encode()).hexdigest()[:20]
            requests.append(dict(id=rid, path=path, offset=begin, length=length))
            begin += length; total += length
    by_namespace = {}
    for i, item in enumerate(definitions):
        if item['namespaceCandidate']:
            by_namespace.setdefault(item['namespaceCandidate'], []).append(i)
    conflicts = [dict(path=name, candidates=[dict(archive=definitions[i]['archive'],
                 path=definitions[i]['path'], status=definitions[i]['status']) for i in indices],
                 activeDefinitionResolved=False)
                 for name, indices in sorted(by_namespace.items()) if len(indices) > 1]
    return dict(schema=1, status='SOURCE_READS_REQUIRED' if requests else 'AVAILABLE_SOURCE_PASS_FINISHED',
                archives=archives, pendingArchives=len(pending), definitions=definitions,
                counts=dict(Counter(d['status'] for d in definitions)), nextRanges=requests,
                nextBytes=total, attemptedPayloadBytes=charged, versionConflicts=conflicts,
                mountedLoadOrderResolved=False, gameRulesReady=False, gameplayQualified=False,
                gameExecuted=False, sourceFilesModified=False,
                nextImplementation='Original free-roam state provider and its reference behavior remain required; '
                                   'decoded tuning data is not that implementation.')
