#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline failure/provenance tests. No Telegram requests or credentials."""
import argparse
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jsnow_scope_tested', ROOT / 'Scripts/probe_jsnow_telegram_continuation.py')
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


class ScopeTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_audio_rejected_before_account_or_network_access(self):
        with tempfile.TemporaryDirectory(prefix='jsnow-fixture-') as directory:
            path = Path(directory)
            bad = path / 'invalid.aac'
            bad.write_bytes(b'not audio')
            a = argparse.Namespace(audio_adts=bad, literal_control=False,
                                   owner_inventory=path / 'must-not-read-account.json')
            report = {}
            with patch.object(m, 'configuration', side_effect=AssertionError('No credentials may be read')) as config:
                with patch('telethon.TelegramClient', side_effect=AssertionError('No client may be instantiated')) as client:
                    with self.assertRaises(ValueError):
                        await m.execute(a, path, report)
                    config.assert_not_called()
                    client.assert_not_called()
            self.assertEqual(report['stage'], 'validate-local-synthetic-fixtures-before-any-network')

    def test_rpc_text_not_copied_and_floodwait_never_retried(self):
        class FloodWaitError(Exception):
            seconds = 123

        report = {}
        m.record_stop(report, FloodWaitError('secret stream key must never be copied'))
        self.assertEqual(report['status'], 'TELEGRAM_RATE_LIMIT_STOPPED_NO_RETRY')
        self.assertEqual(report['serverRequestedWaitSeconds'], 123)
        self.assertFalse(report['automaticRetryScheduled'])
        self.assertNotIn('secret', str(report))
        second = {}
        m.record_stop(second, ValueError('private account details'))
        self.assertEqual(second['stopClass'], 'ValueError')
        self.assertNotIn('private account', str(second))

    def test_no_output_and_returned_bytes_are_not_execution_qualification(self):
        self.assertEqual(m.transport_status({'chunks': []}), 'PRIVATE_STREAM_ACCEPTED_NO_PLAYBACK_OUTPUT_OBSERVED')
        self.assertEqual(m.transport_status({'chunks': [{'bytes': 1}]}), 'PLAYBACK_CHUNKS_RETURNED_EXECUTION_UNVERIFIED')


if __name__ == '__main__':
    unittest.main()
