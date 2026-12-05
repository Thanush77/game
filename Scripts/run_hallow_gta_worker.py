#!/usr/bin/env python3
"""GTA-first worker acceptance. Runs on the current authorized host; never on the phone."""
import argparse
import csv
from datetime import datetime,timezone
import hashlib
import json
import math
import os
from pathlib import Path,PureWindowsPath
import platform
import shutil
import subprocess
import sys
import time


def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()


def validate_target(raw):
    if not isinstance(raw,dict) or raw.get("schema")!="hallow.gta-worker-target/1" or raw.get("architecture")!="x86-64":
        raise ValueError("Expected exact AMD64 GTA target")
    if (raw.get("launchExecutable"),raw.get("gameExecutable"))!=("PlayGTAV.exe","GTA5.exe"): raise ValueError("Unexpected launch target")
    files=raw.get("files")
    if not isinstance(files,list) or not 1<=len(files)<=10_000: raise ValueError("File list bound")
    seen=set()
    for f in files:
        n=f.get("path");s=f.get("size")
        if not isinstance(n,str) or not n or len(n)>240 or "\\" in n or ":" in n or n.startswith("/") or \
           any(p in {"",".",".."} for p in n.split("/")) or any(ord(c)<32 for c in n) or PureWindowsPath(n).is_absolute():
            raise ValueError("Unsafe game path")
        if n.casefold() in seen or type(s) is not int or not 0<s<=1024**4: raise ValueError("Duplicate/invalid file")
        seen.add(n.casefold())
    for name in ["GTA5.exe","PlayGTAV.exe"]:
        h=raw.get("executableIntegrity",{}).get(name,{}).get("sha256","")
        if len(h)!=64 or any(c not in "0123456789abcdef" for c in h): raise ValueError("Executable digest missing")
        if name.casefold() not in seen: raise ValueError("Executable absent from file list")
    return raw


def check_game(root,target):
    missing=[];different=[];verified=[]
    if not root.is_dir(): return {"prepared":False,"missing":["GAME_ROOT_NOT_PREPARED"],"different":[],"executableHashesVerified":[]}
    for entry in target["files"]:
        path=root/entry["path"]
        if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink(): raise ValueError("Game file escapes prepared root")
        if not path.is_file(): missing.append(entry["path"])
        elif path.stat().st_size!=entry["size"]: different.append(entry["path"])
    for name,expected in target["executableIntegrity"].items():
        if name not in {"GTA5.exe","PlayGTAV.exe"}: raise ValueError("Unexpected executable")
        path=root/name
        if path.is_file() and name not in different and name not in missing:
            if sha(path)!=expected["sha256"]: different.append(name)
            else: verified.append(name)
    return {"prepared":not missing and not different,"missing":missing,"different":different,"executableHashesVerified":verified,
            "assetIntegrityScope":"Exact layout/size only; no full asset content hashes"}


def presentmon_summary(path,expected_pid=None,target_fps=120):
    # Deliberately request v1 metrics for stable interval columns; no inferred FPS from video.
    if type(target_fps) is not int or target_fps not in {30,60,90,120}: raise ValueError("Unsupported frame-rate target")
    if path.stat().st_size>64*1024*1024: raise ValueError("PresentMon CSV bound")
    groups={};rejected=0
    with path.open(newline="",encoding="utf-8-sig") as f:
        reader=csv.DictReader(f)
        required={"Application","ProcessID","SwapChainAddress","MsBetweenPresents"}
        if not required.issubset(set(reader.fieldnames or [])): raise ValueError("Expected PresentMon v1 metrics")
        for count,row in enumerate(reader):
            if count>=500_000: raise ValueError("PresentMon row bound")
            try:
                if Path(row["Application"].replace("\\","/")).name.casefold()!="gta5.exe": continue
                pid=int(row["ProcessID"])
                if expected_pid is not None and pid!=expected_pid: continue
                dt=float(row["MsBetweenPresents"])
                if not math.isfinite(dt) or dt<=0 or dt>60_000: rejected+=1;continue
                key=(pid,row["SwapChainAddress"]);groups.setdefault(key,[]).append(dt)
            except (ValueError,KeyError): rejected+=1
    if not groups: return {"status":"NO_GTA_PRESENTATIONS","above60FPS":False,"rejectedRows":rejected,
                           "targetFPS":target_fps,"meetsTargetAverageFPS":False,"gameplayVerified":False}
    (pid,swap),values=max(groups.items(),key=lambda x:math.fsum(x[1]))
    ordered=sorted(values);duration=math.fsum(values)/1000;fps=len(values)/duration
    budget=1000/target_fps
    return {"status":"GTA_PRESENTATION_METRICS_ONLY","processID":pid,"swapchain":swap,"frames":len(values),"seconds":duration,
            "averageFPS":fps,"frameTimeP95Ms":ordered[int((len(ordered)-1)*.95)],
            "framesSlowerThan60FPS":sum(v>1000/60 for v in values),"above60FPS":duration>=30 and fps>60+1e-6,
            "targetFPS":target_fps,"frameBudgetMs":budget,
            "meetsTargetAverageFPS":duration>=30 and fps>=target_fps-1e-6,
            "intervalsOverTargetBudget":sum(v>budget+1e-6 for v in values),
            "rejectedRows":rejected,"gameplayVerified":False,
            "scope":"Game process presentations; menus/loading may be included. No input/display or gameplay proof."}


def windows_d3d_device():
    import ctypes
    result={"attempted":True,"hardwareOnly":True}
    device=ctypes.c_void_p();context=ctypes.c_void_p();level=ctypes.c_uint()
    try:
        create=ctypes.WinDLL("d3d11").D3D11CreateDevice
        create.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_void_p,ctypes.c_uint,ctypes.POINTER(ctypes.c_uint),ctypes.c_uint,
                         ctypes.c_uint,ctypes.POINTER(ctypes.c_void_p),ctypes.POINTER(ctypes.c_uint),ctypes.POINTER(ctypes.c_void_p)]
        create.restype=ctypes.c_long
        levels=(ctypes.c_uint*3)(0xb000,0xa100,0xa000)
        hr=create(None,1,None,0,levels,3,7,ctypes.byref(device),ctypes.byref(level),ctypes.byref(context))
        result.update(hresult=f"0x{hr&0xffffffff:08x}",created=hr>=0,featureLevel=hex(level.value))
    except OSError as error: result.update(created=False,errorType=type(error).__name__)
    finally:
        for p in [context,device]:
            if p.value:
                vtable=ctypes.cast(p,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
                ctypes.WINFUNCTYPE(ctypes.c_ulong,ctypes.c_void_p)(vtable[2])(p)
    return result


def probe_runtime(wine_path=None):
    """Check this machine before a large Telegram restore; never install a runtime."""
    native=platform.system()=="Windows" and platform.machine().lower() in {"amd64","x86_64"}
    wine=bool(platform.system()=="Linux" and platform.machine().lower() in {"amd64","x86_64"}
              and wine_path and wine_path.is_file() and os.access(wine_path,os.X_OK))
    report={"nativeWindows":native,"explicitLinuxWine":wine,"blockers":[]}
    if not native and not wine: report["blockers"].append("WINDOWS_X64_OR_EXPLICIT_LINUX_WINE_RUNTIME_REQUIRED")
    if platform.system()=="Darwin": report["blockers"].append("TELEGRAM_EXECUTION_NOT_VERIFIED_ON_DEVELOPMENT_MAC")
    if native:
        report["d3dDevice"]=windows_d3d_device()
        if not report["d3dDevice"].get("created"): report["blockers"].append("HARDWARE_D3D_DEVICE_UNAVAILABLE")
    return report


def active_game_pids(*, game_only=False):
    """Conservatively preserve a running GTA/launcher before changing its files."""
    names={"gta5.exe"} if game_only else {"gta5.exe","playgtav.exe","gtavlauncher.exe"}
    if platform.system()=="Windows":
        listing=subprocess.check_output(["tasklist.exe","/FO","CSV","/NH"],text=True,timeout=15)
        return [int(row[1]) for row in csv.reader(listing.splitlines()) if len(row)>1 and row[0].casefold() in names]
    if platform.system()=="Linux":
        proc=Path("/proc")
        if not proc.is_dir(): raise RuntimeError("Process enumeration unavailable")
        # Linux comm is truncated to15bytes, including GTAVLauncher.exe.
        process_names=names|{name[:15] for name in names}
        result=[]
        for folder in proc.iterdir():
            if not folder.name.isdigit(): continue
            try: name=(folder/"comm").read_text().strip().casefold()
            except FileNotFoundError: continue  # a process that has just exited
            if name in process_names: result.append(int(folder.name))
        return result
    return []


class GameStartupTimeout(TimeoutError):
    pass


class WindowsGameProcess:
    """Read-only handle retained through capture, including launcher handoff.

    A PID/name alone is insufficient: bind the image path and process creation
    time as well. No terminate, injection or memory-write access is requested.
    """
    def __init__(self, pid):
        import ctypes
        from ctypes import wintypes
        self.pid=pid;self.handle=None
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
        kernel.OpenProcess.restype=wintypes.HANDLE
        kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.CloseHandle.restype=wintypes.BOOL
        kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        kernel.WaitForSingleObject.restype=wintypes.DWORD
        kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,
                                                   ctypes.POINTER(wintypes.DWORD)]
        kernel.QueryFullProcessImageNameW.restype=wintypes.BOOL
        kernel.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
        kernel.GetProcessTimes.restype=wintypes.BOOL
        self.kernel=kernel
        self.handle=kernel.OpenProcess(0x1000|0x100000,False,pid)  # QUERY_LIMITED_INFORMATION | SYNCHRONIZE
        if not self.handle:
            error=ctypes.get_last_error()
            if error==87: raise ProcessLookupError(pid)  # exited between enumeration and OpenProcess
            raise ctypes.WinError(error)
        try:
            size=wintypes.DWORD(32768);image=ctypes.create_unicode_buffer(size.value)
            if not kernel.QueryFullProcessImageNameW(self.handle,0,image,ctypes.byref(size)):
                raise ctypes.WinError(ctypes.get_last_error())
            self.image=Path(image.value)
            created=wintypes.FILETIME();exited=wintypes.FILETIME()
            cpu_kernel=wintypes.FILETIME();cpu_user=wintypes.FILETIME()
            if not kernel.GetProcessTimes(self.handle,ctypes.byref(created),ctypes.byref(exited),
                                          ctypes.byref(cpu_kernel),ctypes.byref(cpu_user)):
                raise ctypes.WinError(ctypes.get_last_error())
            self.created_filetime=(created.dwHighDateTime<<32)|created.dwLowDateTime
        except BaseException:
            self.close()
            raise

    def running(self):
        import ctypes
        if not self.handle: raise RuntimeError("Game observation handle is closed")
        state=self.kernel.WaitForSingleObject(self.handle,0)
        if state==0x102: return True
        if state==0: return False
        raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle=None


def wait_for_windows_game(executable, launched_after_filetime, timeout):
    """Wait for one new instance of this prepared EXE, not for its launcher.

    An existing Rockstar launcher can hand off after PlayGTAV exits; launcher
    exit never ends this wait. This is observation, not parentage/gameplay proof.
    """
    deadline=time.monotonic()+timeout
    expected=executable.resolve()
    while time.monotonic()<deadline:
        matches=[]
        try:
            for pid in active_game_pids(game_only=True):
                try: candidate=WindowsGameProcess(pid)
                except ProcessLookupError: continue
                keep=False
                try:
                    if (candidate.created_filetime>=launched_after_filetime and
                            candidate.image.resolve()==expected and candidate.running()):
                        matches.append(candidate);keep=True
                finally:
                    if not keep: candidate.close()
            if len(matches)>1: raise RuntimeError("Multiple new processes match the prepared GTA executable")
            if matches: return matches.pop()
        finally:
            for candidate in matches: candidate.close()
        remaining=deadline-time.monotonic()
        if remaining>0: time.sleep(min(.5,remaining))
    raise GameStartupTimeout("The prepared GTA5.exe was not observed before the startup deadline")


def run_game(root,target,output,args,report,*,native):
    """Launch once, observe the actual Windows game, then measure only that PID."""
    command=[str(root/target["launchExecutable"])]
    if not native and args.wine: command.insert(0,str(args.wine.resolve()))
    report["commands"].append(command)
    game=None;sampler=None
    with (output/"game-startup.log").open("w") as log:
        # FILETIME and GetProcessTimes share the UTC epoch. Deadlines use monotonic time.
        launch_filetime=time.time_ns()//100+116444736000000000
        process=subprocess.Popen(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
        report["gameLaunchAttempted"]=True;report["launcherPID"]=process.pid
        try:
            if native:
                start=time.monotonic()
                try:
                    game=wait_for_windows_game(root/target["gameExecutable"],launch_filetime,args.startup_timeout)
                except GameStartupTimeout:
                    report["status"]="GTA_PROCESS_NOT_OBSERVED"
                    report["blockers"].append("PREPARED_GTA_PROCESS_STARTUP_TIMEOUT")
                    return 2
                finally:
                    report["startupWaitSeconds"]=time.monotonic()-start
                report["gameProcessObserved"]=True
                report["gameProcess"]={"processID":game.pid,"createdFiletime":game.created_filetime,
                    "imageName":game.image.name,"preparedImagePathMatched":True,
                    "scope":"New process at the exact prepared image path; launcher parentage and gameplay unverified"}
            if args.presentmon:
                if game is None or not game.running():
                    report["status"]="GTA_EXITED_BEFORE_CAPTURE"
                    report["blockers"].append("GAME_EXITED_BEFORE_METRICS_CAPTURE")
                    return 2
                report["presentmonSHA256"]=sha(args.presentmon)
                capture=[str(args.presentmon.resolve()),"--process_id",str(game.pid),"--v1_metrics",
                         "--timed",str(args.seconds),"--terminate_after_timed","--terminate_on_proc_exit",
                         "--session_name",f"hallow-gta-{game.pid}-{time.time_ns():x}",
                         "--no_console_stats","--output_file",str(output/"gta-presentations.csv")]
                report["commands"].append(capture)
                with (output/"presentmon.log").open("w") as pm:
                    sampler=subprocess.Popen(capture,stdout=pm,stderr=subprocess.STDOUT)
                    sampler.wait(timeout=args.seconds+20)
                report["presentationCaptureExitCode"]=sampler.returncode
                if sampler.returncode!=0:
                    report["status"]="GTA_PRESENTATION_CAPTURE_FAILED"
                    return 1
                report["presentationMetrics"]=presentmon_summary(output/"gta-presentations.csv",
                    expected_pid=game.pid,target_fps=args.target_fps)
                if report["presentationMetrics"]["status"]=="NO_GTA_PRESENTATIONS":
                    report["status"]="GTA_PRESENTATIONS_NOT_OBSERVED"
                    report["blockers"].append("OBSERVED_GAME_HAS_NO_PRESENTATION_ROWS")
                    return 2
                report["status"]="GTA_CAPTURE_COMPLETED_GAMEPLAY_UNVERIFIED"
            elif game is not None:
                deadline=time.monotonic()+args.seconds
                while game.running() and time.monotonic()<deadline:
                    time.sleep(min(.5,max(0,deadline-time.monotonic())))
                report["status"]="GTA_PROCESS_OBSERVED_GAMEPLAY_UNVERIFIED"
            else:
                # Linux/Wine has no qualified game-identity observer yet. Keep this
                # launch-only path explicit instead of equating launcher life to GTA.
                try: process.wait(timeout=args.seconds)
                except subprocess.TimeoutExpired: pass
                report["status"]="GTA_LAUNCH_ATTEMPT_RECORDED_GAMEPLAY_UNVERIFIED"
            return 0
        finally:
            # Only the measurement child may be stopped. Preserve the game/launcher.
            try:
                if sampler and sampler.poll() is None:
                    sampler.terminate();sampler.wait(timeout=10)
            finally:
                report["launcherExitCode"]=process.poll()
                report["launcherLeftRunning"]=process.poll() is None
                report["gameLeftRunning"]=None
                if game is not None:
                    try: report["gameLeftRunning"]=game.running()
                    finally: game.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target",type=Path,required=True);p.add_argument("--target-sha256",required=True)
    p.add_argument("--game-root",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--run",action="store_true",help="Launch the game on THIS host after preparation checks")
    p.add_argument("--wine",type=Path,help="Explicit Linux x86-64 Wine executable; no automatic installation")
    p.add_argument("--seconds",type=int,choices=range(30,121),default=60)
    p.add_argument("--startup-timeout",type=int,choices=range(1,901),default=180,
                   help="Windows: wait for the actual prepared GTA5.exe before starting the observation/capture interval")
    p.add_argument("--target-fps",type=int,choices=[30,60,90,120],default=120)
    p.add_argument("--presentmon",type=Path,help="Optional existing official PresentMon console executable on Windows")
    a=p.parse_args();output=a.output.resolve();output.mkdir(parents=True,exist_ok=False)
    report={"atUTC":datetime.now(timezone.utc).isoformat(),"status":"INCOMPLETE","hostPlatform":platform.system(),"hostArchitecture":platform.machine(),
            "targetSHA256":sha(a.target),"sourceSHA256":sha(Path(__file__)),"gameLaunchAttempted":False,"gtaGameplay":False,
            "phoneGameExecution":False,"phoneGameInstallation":False,"telegramWorkerIdentityVerified":False,
            "cocoonWorkerIdentityVerified":False,"targetFPS":a.target_fps,"gameProcessObserved":False,
            "startupTimeoutSeconds":a.startup_timeout,"blockers":[],"commands":[]}
    result=2
    try:
        if report["targetSHA256"]!=a.target_sha256: raise ValueError("Exact GTA target hash mismatch")
        target=validate_target(json.loads(a.target.read_text()));root=a.game_root.resolve()
        report["gameFiles"]=check_game(root,target)
        if not report["gameFiles"]["prepared"]: report["blockers"].append("PREPARED_GTA_INSTALLATION_REQUIRED_ON_WORKER")
        runtime=probe_runtime(a.wine);report["runtime"]=runtime
        native=runtime["nativeWindows"];wine=runtime["explicitLinuxWine"]
        report["blockers"].extend(runtime["blockers"])
        if "d3dDevice" in runtime: report["d3dDevice"]=runtime["d3dDevice"]
        if report["blockers"]: report["status"]="GTA_LAUNCH_PREREQUISITES_NOT_MET"
        elif not a.run: report["status"]="GTA_PREPARED_LAUNCH_NOT_REQUESTED";result=0
        else:
            if a.presentmon and (not native or not a.presentmon.is_file()):
                raise ValueError("PresentMon must name an existing console executable on the native Windows worker")
            # Do not credit or interfere with a game that predates this launch.
            if active_game_pids(): raise ValueError("GTA is already running; preserve that session and use a fresh acceptance run later")
            result=run_game(root,target,output,a,report,native=native)
        report["nextMilestone"]=f"Actual GTA gameplay at {a.target_fps} game frames/s with responsive input; qualify encode/network/phone presentation, frame pacing and sustained heat separately."
    except Exception as error: report["status"]="FAILED";report["failure"]=str(error);result=1
    finally: (output/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"gameLaunchAttempted":report["gameLaunchAttempted"],"blockers":report["blockers"],"receipt":str(output/"receipt.json")}))
    return result


if __name__=="__main__":sys.exit(main())
