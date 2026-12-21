# SPDX-License-Identifier: GPL-3.0-or-later
"""Inventory accessible gameplay definitions; do not infer or execute game rules.

No key material, protected-payload transformation or external XML resources are
accepted. Numeric strings and element ordering are retained for a later,
explicitly qualified game-specific consumer.
"""
import hashlib
from pathlib import PurePosixPath
from xml.parsers import expat

from rpf_archive import Archive, UnsupportedRPF, require
from pso_definition import UnsupportedPSO, parse_pso_definition

MAX_XML_BYTES = 8 * 1_048_576
MAX_XML_NODES = 32_768
MAX_XML_DEPTH = 64
MAX_TOTAL_BYTES = 32 * 1_048_576
CANDIDATE_SUFFIXES = frozenset(('.xml', '.meta', '.ymt', '.ysc'))


def parse_definition(data):
    """Return ordered XML records with exact source identity, without semantics."""
    require(type(data) is bytes and 0 < len(data) <= MAX_XML_BYTES, 'definition-input-bound')
    try:
        data.decode('utf-8-sig', errors='strict')
    except UnicodeError as error:
        raise ValueError('definition-utf8-required') from error
    parser = expat.ParserCreate(encoding='UTF-8')
    parser.buffer_text = True
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    nodes, stack = [], []

    def reject(*_):
        raise ValueError('definition-external-or-declared-content-unsupported')

    def declaration(version, encoding, standalone):
        require(version == '1.0' and (encoding is None or encoding.upper() == 'UTF-8'),
                'definition-declaration-profile')

    def start(name, attributes):
        require(len(stack) < MAX_XML_DEPTH and len(nodes) < MAX_XML_NODES, 'definition-structure-limit')
        require(':' not in name and not any(':' in key or key == 'xmlns' for key in attributes),
                'definition-namespace-unsupported')
        require(len(attributes) <= 128, 'definition-attribute-limit')
        index = len(nodes)
        nodes.append(dict(tag=name, attributes=dict(attributes), content=[]))
        if stack:
            nodes[stack[-1]]['content'].append(index)
        stack.append(index)

    def text(value):
        if stack and value:
            content = nodes[stack[-1]]['content']
            if content and isinstance(content[-1], str):
                content[-1] += value
            else:
                content.append(value)

    parser.XmlDeclHandler = declaration
    parser.StartElementHandler = start
    parser.EndElementHandler = lambda name: stack.pop()
    parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject
    parser.ExternalEntityRefHandler = reject
    parser.ProcessingInstructionHandler = reject
    try:
        parser.Parse(data, True)
    except expat.ExpatError as error:
        raise ValueError('definition-invalid-xml') from error
    require(bool(nodes) and not stack, 'definition-missing-root')
    return dict(sourceSHA256=hashlib.sha256(data).hexdigest(), sourceBytes=len(data),
                rootTag=nodes[0]['tag'], nodes=nodes, engineSemanticsImplemented=False)


def parse_gameplay_definition(data):
    """Dispatch plain bytes only; the source container does not imply behavior."""
    if isinstance(data, bytes) and data.startswith(b'PSIN'):
        return parse_pso_definition(data)
    if isinstance(data, bytes) and data.startswith(b'RBF0'):
        raise UnsupportedPSO('rbf-definition-reader-required')
    result = parse_definition(data)
    result['format'] = 'XML'
    return result


def retrieve_archive(read_at, size, source_sha256, *, maximum_total_bytes=MAX_TOTAL_BYTES):
    """Read plain definition candidates through the bounded RPF reader.

    The caller binds read_at/size to the supplied source digest. The CLI does
    that on a retained, read-only file descriptor and checks file identity.
    The aggregate budget charges attempted payload bytes, including invalid XML.
    """
    require(isinstance(source_sha256, str) and len(source_sha256) == 64 and
            all(c in '0123456789abcdef' for c in source_sha256), 'definition-source-digest')
    require(type(maximum_total_bytes) is int and 0 <= maximum_total_bytes <= MAX_TOTAL_BYTES,
            'definition-total-bound')
    result = dict(schema=1, status='GAMEPLAY_SOURCE_INVENTORY_RECORDED', sourceSHA256=source_sha256,
                  sourceBytes=size, entries=[], retrievedDefinitions=0, attemptedPayloadBytes=0,
                  gameRulesReady=False, gameplayQualified=False, engineSemanticsImplemented=False,
                  completePSODefinitions=0, partialPSODefinitions=0)
    archive = Archive(read_at, size)
    try:
        archive.inspect()
    except UnsupportedRPF as error:
        result.update(status='ARCHIVE_DIRECTORY_UNAVAILABLE', error=str(error), facts=error.facts,
                      archiveBytesRead=archive.bytes_read)
        return result
    result['archiveEntries'] = len(archive.entries)
    for entry in archive.entries:
        suffix = PurePosixPath(entry.path).suffix.casefold()
        if entry.kind == 'directory' or suffix not in CANDIDATE_SUFFIXES:
            continue
        row = dict(path=entry.path, kind=entry.kind, offset=entry.offset,
                   storedBytes=entry.stored_bytes, outputBytes=entry.output_bytes,
                   encrypted=entry.encrypted)
        result['entries'].append(row)
        if entry.encrypted:
            row['status'] = 'ENCRYPTED_PAYLOAD'
        elif suffix == '.ysc':
            row['status'] = 'SCRIPT_RUNTIME_REQUIRED'
        elif entry.kind != 'binary':
            row['status'] = 'BINARY_METADATA_READER_REQUIRED'
        elif entry.output_bytes > MAX_XML_BYTES or entry.stored_bytes > MAX_XML_BYTES:
            row['status'] = 'DOCUMENT_SIZE_LIMIT'
        elif max(entry.output_bytes, entry.stored_bytes) > maximum_total_bytes - result['attemptedPayloadBytes']:
            row['status'] = 'TOTAL_PAYLOAD_LIMIT'
        else:
            result['attemptedPayloadBytes'] += max(entry.output_bytes, entry.stored_bytes)
            try:
                raw = archive.binary(entry, limit=MAX_XML_BYTES)
                row['payloadSHA256'] = hashlib.sha256(raw).hexdigest()
                row['definition'] = parse_gameplay_definition(raw)
            except UnsupportedPSO as error:
                row.update(status='BINARY_METADATA_READER_REQUIRED', error=str(error))
            except (ValueError, UnsupportedRPF) as error:
                limit = str(error) in ('pso-array-value-limit', 'pso-value-complexity-limit',
                                       'pso-schema-record-limit')
                row.update(status='DEFINITION_COMPLEXITY_LIMIT' if limit else 'INVALID_DEFINITION',
                           error=str(error))
            else:
                definition = row['definition']
                if definition['format'] == 'PSO':
                    complete = definition['decodeComplete']
                    row['status'] = 'PSO_DEFINITION_RETRIEVED' if complete else 'PSO_DEFINITION_PARTIAL'
                    result['completePSODefinitions' if complete else 'partialPSODefinitions'] += 1
                else:
                    row['status'] = 'XML_DEFINITION_RETRIEVED'
                result['retrievedDefinitions'] += 1
    result['candidateEntries'] = len(result['entries'])
    result['archiveBytesRead'] = archive.bytes_read
    return result
