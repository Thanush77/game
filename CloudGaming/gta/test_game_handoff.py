# SPDX-License-Identifier: GPL-3.0-or-later
"""Launcher/process/capture orchestration controls, not a live Windows/GTA run."""
import csv
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"Scripts"))
import run_hallow_gta_worker as worker


class Clock:
    def __init__(self): self.now=0
    def monotonic(self): return self.now
    def sleep(self,seconds): self.now+=seconds


class ObservedProcess:
    def __init__(self,pid,image,created=100,alive=True):
        self.pid=pid;self.image=image;self.created_filetime=created
        self.alive=alive;self.closed=False
    def running(self):
        if self.closed: raise AssertionError("use after close")
        return self.alive
    def close(self): self.closed=True


class GameHandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();self.image=self.root/"GTA5.exe"
        self.clock=Clock()
        self.args=SimpleNamespace(wine=None,presentmon=None,startup_timeout=2,seconds=30,target_fps=120)
        self.target={"launchExecutable":"PlayGTAV.exe","gameExecutable":"GTA5.exe"}
        self.report={"commands":[],"blockers":[],"gameProcessObserved":False,"gtaGameplay":False}
        self.launcher=mock.Mock(pid=21)
        self.launcher.poll.return_value=0  # launcher already handed off and exited

    def wait(self,pids,processes,timeout=2):
        with mock.patch.object(worker,"active_game_pids",side_effect=pids), \
             mock.patch.object(worker,"WindowsGameProcess",side_effect=processes), \
             mock.patch.object(worker.time,"monotonic",self.clock.monotonic), \
             mock.patch.object(worker.time,"sleep",self.clock.sleep):
            return worker.wait_for_windows_game(self.image,100,timeout)

    def rows(self,pid,interval=8):
        with (self.root/"gta-presentations.csv").open("w",newline="") as f:
            w=csv.writer(f)
            w.writerow(["Application","ProcessID","SwapChainAddress","MsBetweenPresents"])
            w.writerows(("GTA5.exe",pid,"0x1",interval) for _ in range(4000))

    def test_delayed_process_is_retained_after_wrong_path_old_and_dead_instances(self):
        wrong=ObservedProcess(11,self.root/"elsewhere/GTA5.exe")
        old=ObservedProcess(12,self.image,created=99)
        dead=ObservedProcess(13,self.image,alive=False)
        valid=ObservedProcess(42,self.image)
        selected=self.wait([[11,12,13],[],[42]],[wrong,old,dead,valid])
        self.assertIs(selected,valid);self.assertEqual(self.clock.now,1)
        self.assertTrue(all(p.closed for p in [wrong,old,dead]))
        self.assertFalse(valid.closed);valid.close()

    def test_exited_enumeration_race_is_ignored(self):
        valid=ObservedProcess(42,self.image)
        self.assertIs(self.wait([[11,42]],[ProcessLookupError(11),valid]),valid)
        valid.close()

    def test_ambiguous_game_instances_are_not_arbitrarily_attributed(self):
        first=ObservedProcess(41,self.image);second=ObservedProcess(42,self.image)
        with self.assertRaisesRegex(RuntimeError,"Multiple new processes"):
            self.wait([[41,42]],[first,second])
        self.assertTrue(first.closed and second.closed)

    def test_observation_failure_closes_previously_opened_matches(self):
        first=ObservedProcess(41,self.image)
        with self.assertRaises(PermissionError):
            self.wait([[41,42]],[first,PermissionError("observation unavailable")])
        self.assertTrue(first.closed)

    def test_startup_deadline_is_bounded(self):
        with self.assertRaises(worker.GameStartupTimeout):
            self.wait([[],[],[],[]],[])
        self.assertEqual(self.clock.now,2)

    def test_launcher_exit_does_not_shorten_actual_game_observation(self):
        game=ObservedProcess(42,self.image)
        with mock.patch.object(worker.subprocess,"Popen",return_value=self.launcher), \
             mock.patch.object(worker,"wait_for_windows_game",return_value=game), \
             mock.patch.object(worker.time,"monotonic",self.clock.monotonic), \
             mock.patch.object(worker.time,"sleep",self.clock.sleep):
            result=worker.run_game(self.root,self.target,self.root,self.args,self.report,native=True)
        self.assertEqual(result,0);self.assertEqual(self.clock.now,30)
        self.assertTrue(self.report["gameLeftRunning"])
        self.assertFalse(self.report["launcherLeftRunning"])
        self.assertTrue(game.closed);self.launcher.wait.assert_not_called()
        self.launcher.terminate.assert_not_called();self.assertFalse(self.report["gtaGameplay"])

    def test_startup_timeout_never_starts_capture_or_terminates_launcher(self):
        self.args.presentmon=Path(__file__)
        with mock.patch.object(worker.subprocess,"Popen",return_value=self.launcher) as popen, \
             mock.patch.object(worker,"wait_for_windows_game",side_effect=worker.GameStartupTimeout()):
            result=worker.run_game(self.root,self.target,self.root,self.args,self.report,native=True)
        self.assertEqual(result,2);self.assertEqual(popen.call_count,1)
        self.assertEqual(self.report["status"],"GTA_PROCESS_NOT_OBSERVED")
        self.assertFalse(self.report["gameProcessObserved"])
        self.assertIsNone(self.report["gameLeftRunning"])
        self.launcher.terminate.assert_not_called()

    def test_capture_is_bound_to_game_pid_after_launcher_handoff(self):
        game=ObservedProcess(42,self.image);self.args.presentmon=Path(__file__)
        self.rows(42);sampler=mock.Mock(returncode=0);sampler.poll.return_value=0
        events=[]
        def launched(command,**unused):
            events.append("launcher" if command[0].endswith("PlayGTAV.exe") else "capture")
            return self.launcher if len(events)==1 else sampler
        def observed(*unused):
            events.append("game");return game
        with mock.patch.object(worker.subprocess,"Popen",side_effect=launched) as popen, \
             mock.patch.object(worker,"wait_for_windows_game",side_effect=observed):
            result=worker.run_game(self.root,self.target,self.root,self.args,self.report,native=True)
        self.assertEqual(events,["launcher","game","capture"])
        self.assertEqual(result,0)
        command=popen.call_args_list[1].args[0]
        self.assertEqual(command[command.index("--process_id")+1],"42")
        self.assertNotIn("--process_name",command)
        self.assertIn("--terminate_on_proc_exit",command)
        self.assertIn("--session_name",command)
        self.assertNotIn("--stop_existing_session",command)
        self.assertEqual(self.report["presentationMetrics"]["processID"],42)
        self.assertFalse(self.report["presentationMetrics"]["gameplayVerified"])
        self.assertTrue(game.closed)

    def test_foreign_game_pid_cannot_supply_capture_result(self):
        game=ObservedProcess(42,self.image);self.args.presentmon=Path(__file__)
        self.rows(99);sampler=mock.Mock(returncode=0);sampler.poll.return_value=0
        with mock.patch.object(worker.subprocess,"Popen",side_effect=[self.launcher,sampler]), \
             mock.patch.object(worker,"wait_for_windows_game",return_value=game):
            result=worker.run_game(self.root,self.target,self.root,self.args,self.report,native=True)
        self.assertEqual(result,2)
        self.assertEqual(self.report["status"],"GTA_PRESENTATIONS_NOT_OBSERVED")
        self.assertFalse(self.report["presentationMetrics"]["meetsTargetAverageFPS"])
        self.assertTrue(game.closed)

    def test_game_exit_before_capture_preserves_game_and_closes_observation(self):
        game=ObservedProcess(42,self.image,alive=False);self.args.presentmon=Path(__file__)
        with mock.patch.object(worker.subprocess,"Popen",return_value=self.launcher) as popen, \
             mock.patch.object(worker,"wait_for_windows_game",return_value=game):
            result=worker.run_game(self.root,self.target,self.root,self.args,self.report,native=True)
        self.assertEqual(result,2);self.assertEqual(popen.call_count,1)
        self.assertEqual(self.report["status"],"GTA_EXITED_BEFORE_CAPTURE")
        self.assertFalse(self.report["gameLeftRunning"]);self.assertTrue(game.closed)
        self.launcher.terminate.assert_not_called()

    def test_capture_failure_is_a_failure_and_preserves_game(self):
        game=ObservedProcess(42,self.image);self.args.presentmon=Path(__file__)
        sampler=mock.Mock(returncode=5);sampler.poll.return_value=5
        with mock.patch.object(worker.subprocess,"Popen",side_effect=[self.launcher,sampler]), \
             mock.patch.object(worker,"wait_for_windows_game",return_value=game):
            result=worker.run_game(self.root,self.target,self.root,self.args,self.report,native=True)
        self.assertEqual(result,1);self.assertTrue(self.report["gameLeftRunning"])
        self.assertEqual(self.report["status"],"GTA_PRESENTATION_CAPTURE_FAILED")
        self.assertTrue(game.closed);self.launcher.terminate.assert_not_called()

    def test_capture_timeout_stops_only_the_measurement_child(self):
        game=ObservedProcess(42,self.image);self.args.presentmon=Path(__file__)
        sampler=mock.Mock();sampler.poll.return_value=None
        sampler.wait.side_effect=[subprocess.TimeoutExpired("measurement",50),0]
        with mock.patch.object(worker.subprocess,"Popen",side_effect=[self.launcher,sampler]), \
             mock.patch.object(worker,"wait_for_windows_game",return_value=game):
            with self.assertRaises(subprocess.TimeoutExpired):
                worker.run_game(self.root,self.target,self.root,self.args,self.report,native=True)
        sampler.terminate.assert_called_once();self.launcher.terminate.assert_not_called()
        self.assertTrue(game.closed);self.assertTrue(self.report["gameLeftRunning"])

    def test_unobserved_wine_launch_cannot_report_a_live_game(self):
        self.args.wine=self.root/"wine"
        with mock.patch.object(worker.subprocess,"Popen",return_value=self.launcher):
            result=worker.run_game(self.root,self.target,self.root,self.args,self.report,native=False)
        self.assertEqual(result,0);self.assertFalse(self.report["gameProcessObserved"])
        self.assertIsNone(self.report["gameLeftRunning"])
        self.assertEqual(self.report["commands"][0][0],str(self.args.wine))


if __name__=="__main__": unittest.main()
