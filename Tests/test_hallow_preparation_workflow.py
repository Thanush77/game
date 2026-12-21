"""Orchestration regressions; these are not game or phone acceptance tests."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
sys.path.insert(0, str(ROOT / 'Experiments/ProvingGround/world'))
sys.path.insert(0, str(ROOT / 'Tests'))
import hallow_game as baker
import prepare_hallow_gta as workflow
import test_hallow_gta_preparation as preparation_tests


class BakeryTests(unittest.TestCase):
    def fixture(self, folder):
        area = folder / 'area'; area.mkdir()
        (area / 'area.gltf').write_text('{"asset":{"version":"2.0"}}')
        (area / 'route.json').write_text('{"points":[]}')
        return area, folder / 'out'

    def test_picture_gate_accepts_finite_result_and_rejects_false_or_invalid_measurements(self):
        good = dict(meanLitMAE=4.0, meanMAE=4.2, worstMAE=6.2, litViews=2, **{'pass': True})
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            report = dict(reportPath=str(Path(temp) / 'report.json'))
            baker.gate('check', json.dumps(good), report)
            bad = [dict(good, meanLitMAE=x) for x in (None, True, -1, float('nan'), float('inf'), 6.01)]
            bad += [dict(good, meanMAE=8), dict(good, litViews=0), dict(good, litViews=True),
                    dict(good, **{'pass': False}), dict(good, views=[dict(mae=float('nan'))])]
            for value in bad:
                with self.subTest(value=value), self.assertRaises(baker.PreparationError):
                    baker.gate('check', json.dumps(value), report)
            self.assertNotIn('NaN', (Path(temp) / 'report.json').read_text())

    def test_failure_is_recorded_and_unchanged_source_can_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            area, out = self.fixture(Path(temp))
            def failed(*args):
                baker.fail('injected missing mesh')
            with patch.object(baker, '_prepare', side_effect=failed):
                with self.assertRaisesRegex(baker.PreparationError, 'missing mesh'):
                    baker.prepare(area, out, 'fixture')
            report = json.loads((out / 'prepare-report.json').read_text())
            self.assertEqual(report['status'], 'SCENE_PREPARATION_FAILED')
            self.assertFalse(report['gameplayQualified'])
            def succeeded(*args):
                args[-1]['status'] = 'SCENE_PACKAGE_PREPARED'
            with patch.object(baker, '_prepare', side_effect=succeeded):
                result = baker.prepare(area, out, 'fixture')
            self.assertEqual(result['status'], 'SCENE_PACKAGE_PREPARED')
            self.assertFalse(result['phoneRun'])

    def test_changed_source_settings_tools_or_unbound_outputs_are_not_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            area, out = self.fixture(Path(temp))
            with patch.object(baker, '_prepare'):
                baker.prepare(area, out, 'fixture')
                original = (out / 'prepare-report.json').read_bytes()
                with self.assertRaisesRegex(baker.PreparationError, 'changed'):
                    baker.prepare(area, out, 'fixture', rays='128')
                (area / 'area.gltf').write_text('{"changed":true}')
                with self.assertRaisesRegex(baker.PreparationError, 'changed'):
                    baker.prepare(area, out, 'fixture')
                self.assertEqual((out / 'prepare-report.json').read_bytes(), original)
                (out / 'prepare-inputs.json').unlink()
                with self.assertRaisesRegex(baker.PreparationError, 'no input binding'):
                    baker.prepare(area, out, 'fixture')

    def test_changed_input_mid_bake_and_unsafe_layout_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            area, out = self.fixture(Path(temp))
            def mutate(*args): (area / 'route.json').write_text('{}')
            with patch.object(baker, '_prepare', side_effect=mutate):
                with self.assertRaisesRegex(baker.PreparationError, 'changed during'):
                    baker.prepare(area, out, 'fixture')
            self.assertEqual(json.loads((out / 'prepare-report.json').read_text())['status'],
                             'SCENE_PREPARATION_FAILED')
            for destination in (area, area / 'nested', area.parent):
                with self.assertRaisesRegex(baker.PreparationError, 'separate'):
                    baker.prepare(area, destination, 'fixture')
            (area / 'linked.gltf').symlink_to(area / 'area.gltf')
            with self.assertRaisesRegex(baker.PreparationError, 'symlink'):
                baker.prepare(area, out, 'fixture')

    def test_failed_child_exit_is_retained(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            script = Path(temp) / 'fail.py'; script.write_text('import sys; print("fixture error"); sys.exit(7)')
            report = dict(reportPath=str(Path(temp) / 'report.json'), steps=[])
            with self.assertRaisesRegex(baker.PreparationError, 'exited 7'):
                baker.run('fixture', [script], report)
            saved = json.loads((Path(temp) / 'report.json').read_text())
            self.assertEqual(saved['steps'][0]['exitCode'], 7)
            self.assertIn('fixture error', saved['steps'][0]['outputTail'])


class WorkflowTests(unittest.TestCase):
    def test_source_cli_then_real_scene_failure_and_resume(self):
        # Malformed scene input is rejected before importing heavy bake modules.
        helper = preparation_tests.CommandTests()
        with tempfile.TemporaryDirectory(dir=ROOT / 'Reports/local') as temp:
            folder = Path(temp); archive, manifest, digest = helper.setup_files(folder)
            # Keep real CLI execution, but give its coordination files a private
            # repository root. A test must never release the live build lane.
            (folder / 'Reports/local').mkdir(parents=True)
            (folder / 'Scripts').mkdir()
            script = folder / 'Scripts/prepare_hallow_gta.py'
            shutil.copy2(ROOT / 'Scripts/prepare_hallow_gta.py', script)
            for name in ['jsnow', 'Experiments']:
                (folder / name).symlink_to(ROOT / name, target_is_directory=True)
            for name in ['inspect_hallow_gta_world_ranges.py', 'run_hallow_gta_source_ranges.py']:
                (folder / 'Scripts' / name).symlink_to(ROOT / 'Scripts' / name)
            live_log = ROOT / 'Reports/local/wine-pipeline.log'
            before = live_log.read_bytes()
            def invoke(*args):
                return subprocess.run([sys.executable, str(script), *map(str, args)], cwd=folder,
                                      capture_output=True, text=True, timeout=30)
            workspace = folder / 'Reports/local/work'; area = folder / 'scene-source'; area.mkdir()
            result = invoke('--manifest', manifest, '--workspace', workspace,
                                   '--cached-archive', 'common.rpf', archive, digest,
                                   '--scene-area', area, '--bake-python', sys.executable)
            self.assertEqual(result.returncode, 2, result.stderr)
            report = json.loads((workspace / 'workflow-result.json').read_text())
            self.assertEqual(report['status'], 'SCENE_PREPARATION_FAILED')
            self.assertEqual(report['scene']['exitCode'], 1)
            self.assertFalse(report['gameplayQualified']); self.assertFalse(report['phoneRun'])
            self.assertIn('MISSING_IMPLEMENTATION', report['gameplayProvider']['status'])
            old_log = (workspace / 'scene-attempt-0001.log').read_bytes()
            again = invoke('--resume', '--workspace', workspace)
            self.assertEqual(again.returncode, 2, again.stderr)
            self.assertTrue((workspace / 'scene-attempt-0002.log').is_file())
            self.assertEqual((workspace / 'scene-attempt-0001.log').read_bytes(), old_log)
            self.assertFalse((workspace / 'scene/prepare-report.json').exists())
            self.assertEqual(live_log.read_bytes(), before)
            self.assertIn('CODEX RELEASE build lane', (folder / 'Reports/local/wine-pipeline.log').read_text())

    def test_scene_success_never_qualifies_missing_provider(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'Reports/local') as temp, contextlib.redirect_stdout(io.StringIO()):
            folder = Path(temp); source = folder / 'pass-0001'; source.mkdir()
            (source / 'result.json').write_text(json.dumps(dict(status='AVAILABLE_SOURCE_PASS_FINISHED', nextRanges=[])))
            report = workflow.workflow_result(folder, source, dict(status='SCENE_PREPARATION_FINISHED'))
            self.assertEqual(report['status'], 'GTA_GAMEPLAY_PROVIDER_REQUIRED')
            self.assertFalse(report['gameplayQualified'])
            self.assertEqual(report['delivery']['status'], 'BLOCKED_NO_QUALIFIED_GTA_PROVIDER')
            self.assertEqual((folder / 'workflow-result.json').stat().st_mode & 0o777, 0o600)

    def test_timeout_stops_child_process_group(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp); marker = folder / 'child-finished'
            child = 'import time,pathlib; time.sleep(1); pathlib.Path(' + repr(str(marker)) + ').write_text("finished")'
            parent = 'import subprocess,sys,time; subprocess.Popen([sys.executable,"-c",' + repr(child) + ']); time.sleep(10)'
            with (folder / 'output').open('w') as output:
                with self.assertRaises(subprocess.TimeoutExpired):
                    workflow.run_scene_process([sys.executable, '-c', parent], output, timeout=0.3)
            time.sleep(1.2)
            self.assertFalse(marker.exists())


if __name__ == '__main__': unittest.main()
