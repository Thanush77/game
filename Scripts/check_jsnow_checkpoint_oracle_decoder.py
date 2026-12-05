#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the oracle with LOCAL LITERAL pictures, never remote evidence.

No calculation program, game, Telegram request or account input is decoded.
The literals deliberately include answers to test the checker; they must never
be submitted as a computation experiment or loaded by the production sender.
"""
import argparse
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


oracle = load('literal_decoder_oracle', ROOT / 'Scripts/analyze_jsnow_checkpoint_output.py')
mux = load('literal_decoder_mux', ROOT / 'jsnow/Runtime/TelegramMediaCheckpointCandidate.py')


def literal_picture(values):
    """Single IDR with literal I_PCM blocks only; contains no remote operation."""
    b = mux._base._Bits()
    b.ue(0)
    b.ue(2)
    b.ue(0)
    b.put(0, 16)
    b.ue(0)
    b.put(0, 1)
    b.put(0, 1)
    b.se(0)
    b.ue(1)
    for value in values:
        b.ue(25)
        b.align_zero()
        b.raw(bytes([value]) * 256 + bytes([128]) * 128)
    nal = mux._base._nal(0x65, b)
    unit = mux._base.AccessUnit(0, 'local-literal-verifier-fixture', (nal,), ())
    return mux.candidate_mp4(mux._base._parameter_sets(), [unit])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    a = parser.parse_args()
    out = a.output.resolve()
    out.relative_to(oracle.EVIDENCE)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    case = {'literalInitialState': [0, 0, 0, 0, 1, 1, 1, 1],
            'literalSet': [0, 0, 1, 1, 0, 0, 1, 1],
            'literalReset': [0, 1, 0, 1, 0, 1, 0, 1]}
    # Explicit fixtures, independent of the oracle's expected-layout function.
    layouts = {'bootstrap': [0, 0, 0, 0, 1, 1, 1, 1] + [0] * 16,
               'inputs': case['literalInitialState'] + case['literalSet'] + case['literalReset'],
               'intermediate': [1, 1, 0, 0, 0, 0, 0, 0] * 3,
               'result': [0, 0, 1, 0, 1, 0, 1, 0] * 3}
    report = {'status': 'LOCAL_LITERAL_ORACLE_CHECK_INCOMPLETE',
              'startedUTC': datetime.now(timezone.utc).isoformat(),
              'sourceSHA256': {str(p.relative_to(ROOT)): oracle.digest(p.read_bytes()) for p in
                              (Path(__file__), Path(oracle.__file__), Path(mux.__file__),
                               ROOT / 'jsnow/Runtime/TelegramMediaStateProgram.py')},
              'decoderSHA256': oracle.digest(oracle.FFMPEG.read_bytes()),
              'cases': [], 'networkUsed': False, 'credentialsRead': False,
              'phoneUsed': False, 'gamePayloadBytesRead': 0,
              'sourceCalculationProgramDecoded': False, 'literalFixtureDecodedLocally': True,
              'telegramExecutionQualified': False, 'checkpointReuseQualified': False,
              'G1Complete': False, 'gameplayQualified': False, 'fps120Qualified': False}
    try:
        for name, bits in layouts.items():
            folder = out / name
            folder.mkdir()
            source = folder / 'local-literal.mp4'
            source.write_bytes(literal_picture([64 * v for v in bits]))
            oracle.check_intra_picture_decode_subset(oracle.codec.inspect_mp4(source.read_bytes()))
            frames = oracle.decode_returned(source, folder, 1)
            result = oracle.inspect_luma(frames[0][:oracle.Y_BYTES], case)
            oracle.require(result['exactStageMatches'] == [name], 'LITERAL_STAGE_MATCH_FAILED')
            oracle.require(result['exactFinalStatePictureObserved'] == (name == 'result'),
                           'EARLY_STAGE_MUST_NOT_PASS_AS_RESULT')
            (folder / 'pixel-report.json').write_text(json.dumps(result, indent=2) + '\n')
            report['cases'].append({'literalStage': name, 'exactStageMatches': result['exactStageMatches'],
                                    'inputSHA256': oracle.digest(source.read_bytes()),
                                    'fullLumaPixelsChecked': result['fullLumaPixelsChecked']})
        # A decoder failure is retained as a rejection, not a repaired image.
        folder = out / 'malformed-literal'
        folder.mkdir()
        source = folder / 'not-a-video.mp4'
        source.write_bytes(b'not a media container')
        try:
            oracle.decode_returned(source, folder, 1)
        except oracle.OracleStop as error:
            report['malformedLiteralRejected'] = str(error)
        else:
            raise oracle.OracleStop('MALFORMED_LITERAL_NOT_REJECTED')
        report['status'] = 'LOCAL_LITERAL_DECODER_AND_ORACLE_VERIFIED_NO_REMOTE_RESULT'
    except Exception as error:
        report['stopClass'], report['stopReason'] = type(error).__name__, str(error)
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactsSHA256'] = {str(p.relative_to(out)): oracle.digest(p.read_bytes())
                                    for p in out.rglob('*') if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'G1Complete', 'telegramExecutionQualified')}))
    return 0 if report['status'] == 'LOCAL_LITERAL_DECODER_AND_ORACLE_VERIFIED_NO_REMOTE_RESULT' else 1


if __name__ == '__main__':
    raise SystemExit(main())
