#!/usr/bin/env python3
"""Retrieve readable definitions for the prepared-world rules-provider path.

Only plain RPF payloads or readable XML/PSO exports are accepted. This command
does not decrypt input, execute scripts or certify playable game behavior.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from gameplay_sources import MAX_XML_BYTES, parse_gameplay_definition, retrieve_archive
from rpf_archive import MAX_INPUT, require, stat_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--archive', type=Path)
    inputs.add_argument('--definition', type=Path)
    parser.add_argument('--expected-sha256', help='Expected source digest from the upload catalog or source receipt')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    source = (args.archive or args.definition).absolute()
    output = args.output.resolve()
    output.relative_to(ROOT / 'Reports/local')
    if output.exists():
        raise ValueError('Fresh output directory required')
    # Retain the same descriptor for hashing and payload reads. Reject a final
    # symlink or non-regular input before creating any result directory.
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        maximum = MAX_INPUT if args.archive else MAX_XML_BYTES
        require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= maximum,
                'definition-source-type-or-size')
        digest = hashlib.sha256()
        for offset in range(0, before.st_size, 65_536):
            block = os.pread(fd, min(65_536, before.st_size - offset), offset)
            require(len(block) == min(65_536, before.st_size - offset), 'definition-source-short-read')
            digest.update(block)
        require(stat_identity(os.fstat(fd)) == stat_identity(before), 'definition-source-changed')
        if args.expected_sha256 is not None:
            require(args.expected_sha256 == digest.hexdigest(), 'definition-expected-source-digest')
        started = datetime.now(timezone.utc).isoformat()
        if args.archive:
            result = retrieve_archive(lambda offset, count: os.pread(fd, count, offset),
                                      before.st_size, digest.hexdigest())
        else:
            raw = os.pread(fd, before.st_size, 0)
            definition = parse_gameplay_definition(raw)
            require(definition['sourceSHA256'] == digest.hexdigest(), 'definition-source-changed')
            result = dict(schema=1, status='READABLE_DEFINITION_RETRIEVED',
                          sourceSHA256=digest.hexdigest(), sourceBytes=before.st_size,
                          definition=definition, gameRulesReady=False, gameplayQualified=False)
        require(stat_identity(os.fstat(fd)) == stat_identity(before), 'definition-source-changed')
        sources = [Path(__file__).resolve(), ROOT / 'jsnow/Bakery/gameplay_sources.py',
                   ROOT / 'jsnow/Bakery/rpf_archive.py', ROOT / 'jsnow/Bakery/pso_definition.py']
        receipt = dict(status=result['status'], startedUTC=started,
                       finishedUTC=datetime.now(timezone.utc).isoformat(),
                       inputName=source.name, sourceBytes=before.st_size, sourceSHA256=digest.hexdigest(),
                       expectedSourceDigestMatched=args.expected_sha256 is not None,
                       codeSHA256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in sources},
                       originalFileUnchanged=True, phoneUsed=False, liveTelegram=False,
                       gameRulesReady=False, gameplayQualified=False, fps120Qualified=False,
                       phone20PercentQualified=False, fiveHourHeatQualified=False)
        output.mkdir(parents=True, mode=0o700, exist_ok=False)
        payload = (json.dumps(result, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
        (output / 'definitions.json').write_bytes(payload)
        receipt['definitionsSHA256'] = hashlib.sha256(payload).hexdigest()
        (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        print(json.dumps(dict(status=result['status'], candidates=result.get('candidateEntries'),
                              retrievedDefinitions=result.get('retrievedDefinitions', 1),
                              gameRulesReady=False, gameplayQualified=False)), flush=True)
    finally:
        os.close(fd)


if __name__ == '__main__':
    main()
