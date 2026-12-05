# SM14 prepared software machine

A small experiment requested by the creator: prepare the entire state-transition
function of a tiny CPU, RAM, display and clock as an ordinary data file, then
operate it with fresh input through exact lookups.

Run from the repository root:

```sh
python3 jsnow/SoftwareMachine/experiment.py --output /path/to/a/new/directory
```

Read [the experiment and measured limits](../../Docs/JSNOW-SOFTWARE-MACHINE.md).
The runtime is host-executed Python. This is not a hardware-free processor,
full PC/GPU emulator, HALLOW integration or AAA performance demonstration.
