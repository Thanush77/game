#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline admission/scope checks; no account, service probe or media decode."""
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('checkpoint_scope_tested', ROOT / 'Scripts/probe_jsnow_telegram_checkpoint_output.py')
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


class OutputScopeTests(unittest.IsolatedAsyncioTestCase):
    def test_changed_prepared_manifest_stops_before_candidate_or_account_read(self):
        with patch.object(m, 'sha', return_value='changed'):
            with self.assertRaisesRegex(ValueError, 'Frozen candidate manifest changed'):
                m.fixture(m.EVIDENCE / 'unread-candidate')

    def test_returned_bytes_are_inspected_without_claiming_computed_state(self):
        from test_jsnow_coded_checkpoint_inspection import fixture, atom
        source = fixture()[0]
        result = m.inspect_coded_preview(source, source + atom(b'free', b'changed wrapper'))
        self.assertFalse(result['pixelsDecoded'])
        self.assertFalse(result['checkpointReuseQualified'])
        self.assertTrue(result['comparison']['sameOrderedVCLSequence'])
        self.assertFalse(result['comparison']['sameContainerBytes'])
        self.assertEqual(result['comparison']['unchangedSourceBootstrapSamples'], [1])

    def test_unknown_returned_format_stays_an_explicit_stop(self):
        from test_jsnow_coded_checkpoint_inspection import fixture
        result = m.inspect_coded_preview(fixture()[0], b'unknown video encoding')
        self.assertEqual(result['status'], 'CODED_BYTE_FORMAT_INSPECTION_STOPPED_OUTPUT_RETAINED')
        self.assertIn('stopReason', result)
        self.assertFalse(result['checkpointReuseQualified'])

    def test_unknown_wait_is_local_quiet_period_not_server_expiry(self):
        start = datetime(2026, 11, 7, 15, tzinfo=timezone.utc)
        records = [{'stopClass': 'FloodWaitError', 'finishedUTC': start.isoformat()}]
        early = m.rate_gate(start + timedelta(hours=1), records)
        self.assertFalse(early['allowedNow'])
        self.assertEqual(early['localUnknownWaitQuietHours'], 24)
        late = m.rate_gate(start + timedelta(days=1), records)
        self.assertTrue(late['allowedNow'])
        self.assertFalse(late['serverLimitExpiryEstablished'])
        self.assertFalse(late['automaticRetryScheduled'])

    def test_recorded_wait_and_multiple_limits_take_latest_deadline(self):
        start = datetime(2026, 11, 7, 15, tzinfo=timezone.utc)
        record = {'stopClass': 'FloodWaitError', 'finishedUTC': start.isoformat(), 'serverRequestedWaitSeconds': 60}
        self.assertFalse(m.rate_gate(start + timedelta(seconds=59), [record])['allowedNow'])
        self.assertTrue(m.rate_gate(start + timedelta(seconds=60), [record])['allowedNow'])
        self.assertTrue(m.rate_gate(start, [])['allowedNow'])
        later = dict(record, finishedUTC=(start + timedelta(minutes=10)).isoformat())
        self.assertFalse(m.rate_gate(start + timedelta(minutes=5), [record, later])['allowedNow'])
        with self.assertRaises(ValueError):
            m.rate_gate(datetime(2026, 11, 7), [record])

    async def test_blocked_request_never_reads_account_or_builds_client(self):
        with patch.object(m, 'current_gate', return_value={'allowedNow': False}):
            with patch.object(m, 'configuration', side_effect=AssertionError('No credentials')) as config:
                with patch('telethon.TelegramClient', side_effect=AssertionError('No network client')) as client:
                    report = {}
                    await m.execute(None, None, report, None, None)
                    config.assert_not_called()
                    client.assert_not_called()
                    self.assertEqual(report['status'], 'LOCAL_QUIET_PERIOD_NO_ACCOUNT_ACCESS_OR_NETWORK')

    async def test_changed_upload_bytes_stop_before_account_initialization(self):
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / 'candidate.mp4'
            candidate.write_bytes(b'changed')
            with patch.object(m, 'current_gate', return_value={'allowedNow': True}):
                with patch.object(m, 'configuration', side_effect=AssertionError('No credentials')) as config:
                    with patch('telethon.TelegramClient', side_effect=AssertionError('No client')) as client:
                        with self.assertRaisesRegex(ValueError, 'Candidate changed before upload'):
                            await m.execute(None, None, {}, candidate, {'bytes': 7, 'SHA256': 'not-that-file'})
                        config.assert_not_called()
                        client.assert_not_called()


if __name__ == '__main__':
    unittest.main()
