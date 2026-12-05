#!/usr/bin/env python3
"""Judge a long automatic play run on the iPhone (run_phone.sh replace longplay MINUTES).
  longplay_table.py RUN_DIR
Reads longplay-timeline.jsonl (one line a second, running totals) and longplay.json (written by the app when the time is up).
Prints one row per half hour and writes longplay-summary.json. The game is LibreQuake with its real rules and an automatic player.

Gates, fixed before the first run:
  ran the full time            the app wrote longplay.json and the lines cover the minutes asked for
  speed                        every 10-minute stretch averages 119 pictures a second or more
  late pictures                under 1% in every 10-minute stretch (late = shown more than 12.5 ms after the one before)
  graphics chip                busy share 20% or less in every 10-minute stretch (graphics time per picture x pictures per second)
  heat                         the phone's own heat level stays "normal" for the whole run
  memory                       free memory at the end is not more than 200 MB below the first minute's"""
import json, sys
from pathlib import Path

run = Path(sys.argv[1]); HEAT = ['normal', 'fair', 'serious', 'critical']
rows = [json.loads(l) for l in (run/'longplay-timeline.jsonl').read_text().splitlines() if l.strip().startswith('{') and l.strip().endswith('}')]
if len(rows) < 3: raise SystemExit('the timeline has fewer than three lines; nothing to judge')
end = json.loads((run/'longplay.json').read_text()) if (run/'longplay.json').exists() else None

def stretch(a, b):
    """Figures between two timeline lines (totals are running sums, so a stretch is a difference)."""
    dt = b['t'] - a['t']; shown = b['shown'] - a['shown']; gpuN = b['gpuFrames'] - a['gpuFrames']; steps = b['rulesSteps'] - a['rulesSteps']
    fps = shown / dt if dt > 0 else 0; gpu_ms = (b['gpuSeconds'] - a['gpuSeconds']) / gpuN * 1000 if gpuN else 0
    return dict(fromMinute=a['t'] / 60, toMinute=b['t'] / 60, framesPerSecond=fps, lateShare=(b['late'] - a['late']) / shown if shown else 1,
                gpuMs=gpu_ms, gpuBusyShare=gpu_ms * fps / 1000, rulesMsPerStep=(b['rulesSeconds'] - a['rulesSeconds']) / steps * 1000 if steps else 0,
                rulesStepsPerSecond=steps / dt if dt > 0 else 0)

def cut(seconds):
    """Split the run into stretches of the given length; a last piece shorter than half a stretch joins the one before."""
    marks = [rows[0]]
    for r in rows:
        if r['t'] - marks[-1]['t'] >= seconds: marks.append(r)
    if marks[-1] is not rows[-1]:
        if len(marks) > 1 and rows[-1]['t'] - marks[-1]['t'] < seconds / 2: marks[-1] = rows[-1]
        else: marks.append(rows[-1])
    out = []
    for a, b in zip(marks, marks[1:]):
        s = stretch(a, b); inside = [r for r in rows if a['t'] <= r['t'] <= b['t']]
        s.update(heatMost=max(r['heat'] for r in inside), batteryEnd=b['battery'], freeMBLeast=min(r['freeMB'] for r in inside), deaths=b['deaths'] - a['deaths']); out.append(s)
    return out

ten = cut(600); half = cut(1800); whole = stretch(rows[0], rows[-1]); minutes = rows[-1]['t'] / 60
asked = end['minutesAsked'] if end else None
first_free = min(r['freeMB'] for r in rows if r['t'] <= 60) if any(r['t'] <= 60 for r in rows) else rows[0]['freeMB']
gates = {
    'ran the full time': bool(end and end.get('finished') and minutes >= asked - 0.2),
    'speed: 119 or more in every 10 minutes': min(s['framesPerSecond'] for s in ten) >= 119,
    'late pictures under 1% in every 10 minutes': max(s['lateShare'] for s in ten) < 0.01,
    'graphics chip busy 20% or less in every 10 minutes': max(s['gpuBusyShare'] for s in ten) <= 0.20,
    'heat stays normal': max(r['heat'] for r in rows) == 0,
    'memory does not run down': rows[-1]['freeMB'] >= first_free - 200,
}
heat_seconds = {HEAT[h]: sum(1 for r in rows if r['heat'] == h) for h in range(4) if any(r['heat'] == h for r in rows)}
summary = dict(kind='jsnow-long-play', game='LibreQuake (open game), real rules, automatic player', level=rows[-1]['level'], minutesAsked=asked, minutesCovered=minutes,
               whole=whole, worstTenMinutes=dict(framesPerSecond=min(s['framesPerSecond'] for s in ten), lateShare=max(s['lateShare'] for s in ten), gpuBusyShare=max(s['gpuBusyShare'] for s in ten)),
               heatSecondsByLevel=heat_seconds, batteryStart=rows[0]['battery'], batteryEnd=rows[-1]['battery'], charging=sorted({r['charging'] for r in rows}),
               freeMBFirstMinute=first_free, freeMBEnd=rows[-1]['freeMB'], deaths=rows[-1]['deaths'], levelRestartsByTheTest=rows[-1]['restarts'],
               gates=gates, verdict='PASSED' if all(gates.values()) else 'FAILED', halfHours=half, tenMinutes=ten)
(run/'longplay-summary.json').write_text(json.dumps(summary, indent=1))

print(f"Long play: {summary['game']}, level `{summary['level']}`, {minutes:.0f} minutes" + (f" of {asked:.0f} asked" if asked else " (the app has not written its end file)") + f". Run folder: `{run.name}`.\n")
print('| Minutes | Pictures a second | Late | Graphics time | Graphics chip busy | Rules, each step | Heat | Battery |')
print('|---|---|---|---|---|---|---|---|')
for s in half:
    print(f"| {s['fromMinute']:.0f} to {s['toMinute']:.0f} | {s['framesPerSecond']:.1f} | {100 * s['lateShare']:.2f}% | {s['gpuMs']:.2f} ms | {100 * s['gpuBusyShare']:.1f}% | {s['rulesMsPerStep']:.2f} ms | {HEAT[s['heatMost']]} | {100 * s['batteryEnd']:.0f}% |")
print(f"\nWhole run: {whole['framesPerSecond']:.1f} pictures a second, {100 * whole['lateShare']:.2f}% late, graphics chip {100 * whole['gpuBusyShare']:.1f}% busy, rules {whole['rulesMsPerStep']:.2f} ms a step. "
      f"The automatic player died {summary['deaths']} times and started again.\n")
for name, ok in gates.items(): print(f"- {name}: {'yes' if ok else 'NO'}")
print(f"\nVerdict: {summary['verdict']}")
