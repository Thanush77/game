#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic provenance/rejection tests; never a Telegram execution receipt."""
import copy
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('checkpoint_evidence_oracle', ROOT / 'Scripts/analyze_jsnow_checkpoint_output.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.manifest = (m.EVIDENCE / 'checkpoint-approach-v1/candidates-v1/receipt.json').read_bytes()
        self.case = json.loads(self.manifest)['cases'][1]
        self.record = {
            'status': 'SERVER_CODED_PREVIEW_RETRIEVED_REUSE_AND_COMPUTATION_UNVERIFIED',
            'preparedReceiptSHA256': m.digest(self.manifest), 'selectedCase': copy.deepcopy(self.case),
            'candidateSHA256': self.case['SHA256'], 'candidateBytes': self.case['bytes'],
            'transmittedCandidateSHA256': self.case['SHA256'], 'transmittedCandidateBytes': self.case['bytes'],
            'rateGate': {'allowedNow': True}}
        for key in ('networkUsed', 'credentialsRead', 'ownerBindingMatched',
                    'protectedInputsUnchanged', 'sourceUnchanged'):
            self.record[key] = True
        for key in ('sourceVideoDecodedLocally', 'senderEvaluatesNextState', 'thumbnailOrCoverSupplied',
                    'profileChanged', 'automaticRetryScheduled', 'phoneUsed',
                    'serverCheckpointQualified', 'checkpointReuseQualified', 'gameExecutorEstablished'):
            self.record[key] = False
        for key in ('unattachedUploadsCompleted', 'ownUploadMediaRequestsCompleted', 'codedPreviewDownloadsCompleted'):
            self.record[key] = 1
        for key in ('messagesSent', 'channelsCreated', 'callsCreatedOrJoined', 'gamePayloadBytesRead'):
            self.record[key] = 0
        start = datetime(2026, 11, 9, tzinfo=timezone.utc)
        for i, key in enumerate(('startedUTC', 'candidateUploadStartedUTC', 'candidateUploadCompletedUTC',
                                 'ownMediaRequestStartedUTC', 'ownMediaResponseReceivedUTC',
                                 'codedPreviewDownloadStartedUTC', 'codedPreviewDownloadCompletedUTC', 'finishedUTC')):
            self.record[key] = (start + timedelta(seconds=i)).isoformat()

    def test_synthetic_consistent_record_returns_only_case_not_qualification(self):
        self.assertEqual(m.validate_record(self.record, self.manifest), self.case)
        self.assertFalse(self.record['serverCheckpointQualified'])

    def test_changed_controls_cannot_inherit_candidate_identity(self):
        self.record['selectedCase']['literalSet'][0] ^= 1
        with self.assertRaisesRegex(m.OracleStop, 'CASE_BINDING'):
            m.validate_record(self.record, self.manifest)

    def test_changed_manifest_even_with_updated_hash_requires_review(self):
        changed = self.manifest + b'\n'
        self.record['preparedReceiptSHA256'] = m.digest(changed)
        with self.assertRaisesRegex(m.OracleStop, 'MANIFEST_BINDING'):
            m.validate_record(self.record, changed)

    def test_transmitted_bytes_must_match_the_prepared_case(self):
        self.record['transmittedCandidateSHA256'] = 'different-upload'
        with self.assertRaisesRegex(m.OracleStop, 'TRANSMITTED_BYTES_BINDING'):
            m.validate_record(self.record, self.manifest)

    def test_offline_or_failed_run_is_not_a_server_response(self):
        for status in ('OFFLINE_OUTPUT_INSPECTION_PLAN_NO_NETWORK', 'CODED_OUTPUT_INSPECTION_STOPPED_NO_CHECKPOINT_CLAIM'):
            r = dict(self.record, status=status)
            with self.assertRaisesRegex(m.OracleStop, 'NO_RECORDED_CODED_SERVER_OUTPUT'):
                m.validate_record(r, self.manifest)

    def test_required_recorded_actions_and_protections(self):
        for key, bad in (('ownerBindingMatched', False), ('sourceUnchanged', False),
                         ('thumbnailOrCoverSupplied', True), ('senderEvaluatesNextState', True),
                         ('sourceVideoDecodedLocally', True), ('messagesSent', 1),
                         ('codedPreviewDownloadsCompleted', 0), ('ownUploadMediaRequestsCompleted', True)):
            with self.subTest(key=key), self.assertRaises(m.OracleStop):
                m.validate_record(dict(self.record, **{key: bad}), self.manifest)

    def test_incomplete_or_reversed_timestamps_are_rejected(self):
        r = dict(self.record)
        del r['ownMediaResponseReceivedUTC']
        with self.assertRaises(m.OracleStop):
            m.validate_record(r, self.manifest)
        r = dict(self.record, ownMediaResponseReceivedUTC='2026-11-08T00:00:00+00:00')
        with self.assertRaisesRegex(m.OracleStop, 'TIME_ORDER'):
            m.validate_record(r, self.manifest)
        r['ownMediaResponseReceivedUTC'] = '2026-11-09T00:00:04'
        with self.assertRaises(m.OracleStop):
            m.validate_record(r, self.manifest)

    def test_known_stop_or_nonadmission_cannot_qualify(self):
        for fields in ({'stopClass': 'FloodWaitError'}, {'rateGate': {'allowedNow': False}}):
            with self.assertRaisesRegex(m.OracleStop, 'NOT_ADMITTED_OR_STOPPED'):
                m.validate_record(dict(self.record, **fields), self.manifest)

    def test_local_artifact_bounds_and_path_escape_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / 'ok').write_bytes(b'abc')
            self.assertEqual(m.read_bounded(m.child_file(folder, 'ok'), 3), b'abc')
            for name in ('../ok', '/tmp/ok', '.', '', None):
                with self.subTest(name=name), self.assertRaises(m.OracleStop):
                    m.child_file(folder, name)
            with self.assertRaises(m.OracleStop):
                m.read_bounded(folder / 'ok', 2)

    def local_collection_fixture(self, folder):
        from check_jsnow_checkpoint_oracle_decoder import literal_picture
        preview = literal_picture([0, 64] * 12)
        (folder / 'server-video-preview.bin').write_bytes(preview)
        (folder / 'prepared-candidate-receipt.json').write_bytes(self.manifest)
        self.record.update({
            'preparedReceiptSnapshot': 'prepared-candidate-receipt.json',
            'sourceSHA256': {rel: m.digest((ROOT / rel).read_bytes()) for rel in m.COLLECTOR_SOURCES},
            'serverCodedPreview': {'path': 'server-video-preview.bin', 'SHA256': m.digest(preview),
                                  'bytes': len(preview), 'width': 128, 'height': 48},
            'artifactsSHA256': {p.name: m.digest(p.read_bytes()) for p in folder.iterdir()}})
        path = folder / 'receipt.json'
        path.write_text(json.dumps(self.record))
        return path, m.EVIDENCE / 'checkpoint-approach-v1/candidates-v1'

    def test_synthetic_file_chain_yields_bytes_without_decoder_or_attestation(self):
        with tempfile.TemporaryDirectory(dir=m.EVIDENCE, prefix='synthetic-oracle-test-') as directory:
            args = self.local_collection_fixture(Path(directory))
            with patch.object(m, 'decode_returned', side_effect=AssertionError('No decoder')) as decode:
                record, case, raw, video = m.load_record(*args)
                decode.assert_not_called()
            self.assertEqual(case, self.case)
            self.assertEqual(m.digest(raw), record['serverCodedPreview']['SHA256'])
            self.assertEqual(len(video.samples), 1)
            self.assertFalse(record['serverCheckpointQualified'])

    def test_modified_artifact_and_unexpected_source_list_rejected(self):
        with tempfile.TemporaryDirectory(dir=m.EVIDENCE, prefix='synthetic-oracle-test-') as directory:
            folder = Path(directory)
            args = self.local_collection_fixture(folder)
            path = folder / 'server-video-preview.bin'
            original = path.read_bytes()
            path.write_bytes(original + b'changed')
            with self.assertRaisesRegex(m.OracleStop, 'ARTIFACT_HASH_MISMATCH'):
                m.load_record(*args)
            path.write_bytes(original)
            self.record['sourceSHA256'] = {'unexpected-file-never-read': 'bad'}
            args[0].write_text(json.dumps(self.record))
            with self.assertRaisesRegex(m.OracleStop, 'SOURCE_INVENTORY_MISMATCH'):
                m.load_record(*args)

    def test_copied_source_response_stops_before_any_decoder(self):
        with tempfile.TemporaryDirectory(dir=m.EVIDENCE, prefix='synthetic-oracle-test-') as directory:
            folder = Path(directory)
            args = self.local_collection_fixture(folder)
            original = (args[1] / self.case['path']).read_bytes()
            path = folder / 'server-video-preview.bin'
            path.write_bytes(original)
            self.record['serverCodedPreview'].update(SHA256=m.digest(original), bytes=len(original))
            self.record['artifactsSHA256'][path.name] = m.digest(original)
            args[0].write_text(json.dumps(self.record))
            with patch.object(m, 'decode_returned', side_effect=AssertionError('Must not decode')) as decode:
                with self.assertRaisesRegex(m.OracleStop, 'SOURCE_CODED_PICTURE_REUSED'):
                    m.load_record(*args)
                decode.assert_not_called()


if __name__ == '__main__':
    unittest.main()
