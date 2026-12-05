# SPDX-License-Identifier: GPL-3.0-or-later
"""Negative acceptance controls: game identity and real presentation intervals."""
import copy
import csv
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"Scripts"))
from run_hallow_gta_worker import active_game_pids,check_game,presentmon_summary,probe_runtime,validate_target


class GTAWorkerAcceptanceTests(unittest.TestCase):
    def target(self):
        return {"schema":"hallow.gta-worker-target/1","architecture":"x86-64","launchExecutable":"PlayGTAV.exe","gameExecutable":"GTA5.exe",
                "files":[{"path":"GTA5.exe","size":4},{"path":"PlayGTAV.exe","size":4}],
                "executableIntegrity":{name:{"sha256":hashlib.sha256(data).hexdigest()} for name,data in [("GTA5.exe",b"game"),("PlayGTAV.exe",b"play")]}}
    def test_target_paths_and_duplicate_reject(self):
        for path in ["../outside","/outside","C:/outside","a\\b","a//b","a/./b"]:
            target=self.target();target["files"][0]["path"]=path
            with self.assertRaises(ValueError):validate_target(target)
        target=self.target();target["files"].append({"path":"gta5.EXE","size":4})
        with self.assertRaises(ValueError):validate_target(target)
    def test_same_size_executable_corruption_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);target=validate_target(self.target())
            for name,data in [("GTA5.exe",b"game"),("PlayGTAV.exe",b"play")]: (root/name).write_bytes(data)
            self.assertTrue(check_game(root,target)["prepared"])
            (root/"GTA5.exe").write_bytes(b"fake")
            result=check_game(root,target);self.assertFalse(result["prepared"]);self.assertIn("GTA5.exe",result["different"])
    def test_executable_digest_and_root_escape_reject(self):
        target=self.target();target["executableIntegrity"]["GTA5.exe"]["sha256"]="bad"
        with self.assertRaises(ValueError):validate_target(target)
        with tempfile.TemporaryDirectory() as folder,tempfile.TemporaryDirectory() as outside:
            root=Path(folder);remote=Path(outside)/"file";remote.write_bytes(b"game");(root/"GTA5.exe").symlink_to(remote)
            with self.assertRaises(ValueError):check_game(root,self.target())
    def metric(self,intervals,application="GTA5.exe",pid=42,swap="0x1",extras=()):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"frames.csv"
            with p.open("w",newline="") as f:
                writer=csv.writer(f);writer.writerow(["Application","ProcessID","SwapChainAddress","MsBetweenPresents"])
                writer.writerows((application,pid,swap,dt) for dt in intervals);writer.writerows(extras)
            return presentmon_summary(p,expected_pid=42)
    def test_sixty_fps_and_short_capture_cannot_pass(self):
        self.assertFalse(self.metric([1000/60]*1861)["above60FPS"])
        self.assertFalse(self.metric([10]*100)["above60FPS"])
    def test_seventy_five_presentation_fps_is_not_gameplay_proof(self):
        result=self.metric([1000/75]*2251)
        self.assertTrue(result["above60FPS"]);self.assertFalse(result["gameplayVerified"])
        self.assertAlmostEqual(result["averageFPS"],75)
        self.assertFalse(result["meetsTargetAverageFPS"])
    def test_120_target_is_separate_from_average_and_gameplay_proof(self):
        result=self.metric([1000/120]*3601)
        self.assertEqual(result["targetFPS"],120)
        self.assertTrue(result["meetsTargetAverageFPS"])
        self.assertEqual(result["intervalsOverTargetBudget"],0)
        self.assertFalse(result["gameplayVerified"])
        self.assertFalse(self.metric([1000/119]*3601)["meetsTargetAverageFPS"])
        self.assertFalse(self.metric([1000/120]*120)["meetsTargetAverageFPS"])
        # An average above 120 cannot conceal alternating stalls/fast presents.
        uneven=self.metric([4,12]*2000)
        self.assertTrue(uneven["meetsTargetAverageFPS"])
        self.assertEqual(uneven["intervalsOverTargetBudget"],2000)
        self.assertGreater(uneven["frameTimeP95Ms"],uneven["frameBudgetMs"])
    def test_foreign_process_and_multiple_swapchains_do_not_inflate_fps(self):
        result=self.metric([20]*1501,extras=[("GTA5.exe",42,"0x2",20)]*1501+[("encoder.exe",42,"0x1",1)]*30000+[("GTA5.exe",99,"0x1",1)]*30000)
        self.assertFalse(result["above60FPS"]);self.assertAlmostEqual(result["averageFPS"],50)
    def test_invalid_intervals_and_non_gta_reject(self):
        result=self.metric([float("nan"),float("inf"),-1,0])
        self.assertEqual(result["status"],"NO_GTA_PRESENTATIONS");self.assertFalse(result["above60FPS"])
        self.assertEqual(self.metric([10]*3100,application="video.exe")["status"],"NO_GTA_PRESENTATIONS")
    def test_mac_runtime_probe_never_claims_game_capability(self):
        with mock.patch("run_hallow_gta_worker.platform.system",return_value="Darwin"):
            result=probe_runtime()
        self.assertFalse(result["nativeWindows"]);self.assertFalse(result["explicitLinuxWine"])
        self.assertIn("TELEGRAM_EXECUTION_NOT_VERIFIED_ON_DEVELOPMENT_MAC",result["blockers"])
    def test_running_windows_launcher_is_preserved_as_well_as_game(self):
        listing='"GTA5.exe","123","Console","1","1 K"\n"PlayGTAV.exe","456","Console","1","1 K"\n"other.exe","789","Console","1","1 K"\n'
        with mock.patch("run_hallow_gta_worker.platform.system",return_value="Windows"), \
             mock.patch("run_hallow_gta_worker.subprocess.check_output",return_value=listing):
            self.assertEqual(active_game_pids(),[123,456])


if __name__=="__main__":unittest.main()
