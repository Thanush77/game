#!/usr/bin/env python3
"""Validate reported Metal drawable timing separately from game render counts."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--game-receipt",type=Path,required=True)
parser.add_argument("--presentation",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,message):
    if not ok:raise ValueError(message)
game=json.loads(args.game_receipt.read_text());raw=game["phone"];p=json.loads(args.presentation.read_text())
require(game["gameRenderInputExitDemonstrated"] and raw["nativeMetalDisplayActive"] and raw["presentationReportWritten"],"Native game/display run not demonstrated")
require(p["schema"]=="jsnow.native-metal-presentation/1" and p["maximumScreenFPS"]==120 and p["requestedFPS"]==120,"Wrong display configuration")
require(p["submitted"]==raw["presents"]==raw["draws"] and not p["pendingTimedOut"] and not p["nonMonotonicCallbacks"],"Incomplete or mismatched drawable callbacks")
require(p["submitted"]==p["presented"]+p["skippedOrUnknown"],"Lost presentation accounting")
samples=p["samples"];require(30<len(samples)==p["submitted"]<=p["observationCapacity"]==4096,"This checker requires a complete bounded observation window")
require(len({s["drawableID"] for s in samples})==len(samples),"Duplicate drawable IDs")
require([s["sequence"] for s in samples]==list(range(1,len(samples)+1)),"Noncontiguous game submission sequence")
valid=[s for s in samples if math.isfinite(s["presentedTime"]) and s["presentedTime"]>0]
require(len(valid)==p["presented"],"Zero/unknown presentation times counted as shown")
times=[s["presentedTime"] for s in valid];require(all(b>a for a,b in zip(times,times[1:])),"Nonincreasing shown timestamps")
require(abs(times[0]-p["firstPresentedTime"])<1e-9 and abs(times[-1]-p["lastPresentedTime"])<1e-9,"Reported time bounds differ")
span=times[-1]-times[0];require(span>2.5 and abs(span-p["spanSeconds"])<1e-9,"Observation span too short or incorrect")
rate=(len(times)-1)/span;require(abs(rate-p["presentedPerSecond"])<1e-8,"Reported rate arithmetic differs")
def window(values):
    intervals=sorted(b-a for a,b in zip(values,values[1:]));duration=values[-1]-values[0]
    return {"shownFrames":len(values),"spanSeconds":duration,"presentationsPerSecond":(len(values)-1)/duration,
        "p50IntervalMilliseconds":intervals[int((len(intervals)-1)*.50)]*1000,
        "p95IntervalMilliseconds":intervals[int((len(intervals)-1)*.95)]*1000,
        "p99IntervalMilliseconds":intervals[int((len(intervals)-1)*.99)]*1000,"maximumIntervalMilliseconds":intervals[-1]*1000}
all_frames=window(times)
# Fixed, declared startup exclusion: first30submitted frames. Never search for
# the fastest interval or count a zero timestamp as an onscreen presentation.
steady_values=[s["presentedTime"] for s in valid if s["sequence"]>30];steady=window(steady_values)
observed=119<=steady["presentationsPerSecond"]<=121 and steady["p99IntervalMilliseconds"]<=9
report={"status":"SMALL_REAL_GAME_APPROX_120_METAL_PRESENTATIONS_OBSERVED" if observed else "SMALL_REAL_GAME_NATIVE_PRESENTATION_TIMING_OBSERVED",
    "checkedUTC":datetime.now(timezone.utc).isoformat(),"build":raw["build"],"processID":raw["processID"],"gameRunID":raw["runID"],
    "timingSource":p["timingSource"],"association":"Native runner writes the sidecar alongside its game report; complete submission sequence/count matched",
    "allPresentedFrames":all_frames,"startupExclusionSubmittedFrames":30,"steadyWindow":steady,
    "unknownOrSkippedSequences":[s["sequence"] for s in samples if s["presentedTime"]<=0],"sampledDistinctGPUImages":raw["uniqueGPUFrames"],
    "newGameDrawPerSubmission":True,"shortSmallGame120PresentationObserved":observed,
    "allDisplayedImageContentsHashed":False,"physicalPhotonTimingMeasured":False,"AAAQualified":False,"longSessionHeatQualified":False,
    "customerFlowComplete":False,"artifactSHA256":{str(p.resolve()):sha(p) for p in [args.game_receipt,args.presentation,Path(__file__)]}}
output=args.output.resolve();output.relative_to(ROOT / "Reports/local");require(not output.exists(),"Fresh output required")
output.write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({k:report[k] for k in ["status","allPresentedFrames","steadyWindow","unknownOrSkippedSequences"]}))
