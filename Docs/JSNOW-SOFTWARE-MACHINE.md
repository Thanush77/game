# A whole tiny computer prepared as data

8 November 2026 (IST). The creator asked to start small and try implementing
the entire hardware system in software. This experiment implements one complete,
explicitly bounded custom machine and prepares every possible next state.
It is original experiment code; no claim of a new computing principle or
processor-free execution is made.

Think of a book with one page for every possible situation. Each page tells the
machine exactly what its registers, memory and screen become after one clock
edge. During execution, the driver looks up that page instead of repeating the
machine's instruction decoding and arithmetic. The driver still physically runs.

## The machine

SM14 has a 2-bit program counter, a 2-bit accumulator, two 2-bit RAM cells,
a four-pixel monochrome display, a halt latch and a two-phase virtual clock.
These sum to 14 state bits. An external input bus supplies two bits. A fixed
four-word program is stored in the package; its words are five bits each.

The eight instructions load an immediate, read input, add, store RAM, read RAM,
conditionally branch, update pixels or halt. The preparation model uses a
NAND-gate two-bit adder. Instructions execute on the rising clock edge; the
other edge changes only clock phase. A halted machine retains its program/data
state while externally supplied clock edges can still change phase.

This defines a complete tiny custom computer. It does not model an x86 PC,
modern GPU, operating system, network controller, audio device or AAA game.
The four-pixel peripheral is not a shader/rasterization GPU.

## What preparation actually replaces

For each fixed program there are 16,384 possible internal states and four input
values. Preparation calculates all 65,536 next states and stores each in two
bytes: 131,072 bytes of table data. The sealed demonstration package is
131,239 bytes including its header. It can be stored as an ordinary file;
this run did not upload it or contact Telegram.

At runtime one table lookup updates the entire machine state. The preparation
model, including its virtual arithmetic and instruction dispatch, is not called.
The test replaces that model with a function that rejects any call to establish
this separation. Index construction, memory reads, counters, input handling and
output still execute on this Mac's CPU. No Internet computation or remote
execution is concealed behind the lookup.

Preparation is specific to the program and declared state model. Changing those
requires new preparation. Complete tables grow exponentially with added state
bits. A full AAA world cannot be inferred from this finite example; a compact,
exact representation and economical handling of fresh state would need separate
evidence. A smaller representation would still need a physical lookup driver.

## Actual observed result

Evidence: `Reports/local/jsnow-software-machine-20261108/whole-machine-v1/`.

- Four programs cover all eight opcodes and all four pixel-update modes.
  An independently written integer/array oracle checks every state/input pair
  for each program: 262,144 exact comparisons.
- Eight checks pass, including the NAND adder, all state round trips, real
  memory/display changes, halt/clock behavior, invalid-input atomic rejection,
  damaged-package rejection and snapshot ownership/continuation.
- The demonstration's 16 inputs are selected after package preparation using
  the host's random source. They are recorded, not assumed in advance.
  All 128 clock edges agree with the independent oracle. Thus the output is
  input-dependent rather than a predetermined playback sequence.
- Saving and restoring the actual machine state gives identical continuation
  over 100 further inputs.
- With no driver calls for 0.057701122 seconds, 100 pending inputs produce
  zero virtual clock edges and no state change. This is an observed control for
  this implementation, not a universal experimental proof about computation.
- Local preparation used 0.444116 process CPU seconds in this run. The short
  demonstration plus its oracle used 0.000720 process CPU seconds. These are
  diagnostic timings, not frame rates, energy measurements or phone utilization.

`receipt.json` seals sources, package, outputs and exact limitations. The
`display-trace.svg` depicts the four output pixels after each fresh input;
it is a recorded trace, not a game screenshot. `saved-state.json` and
`live-input-trace.json` retain the actual state and inputs.

## Reproduce

From the repository root, choose a new output directory:

```sh
python3 jsnow/SoftwareMachine/experiment.py \
  --output Reports/local/jsnow-software-machine-20261108/whole-machine-NEXT
```

Sources are in `jsnow/SoftwareMachine/machine.py`, `checks.py` and
`experiment.py`. Only standard-library Python is required. No app, phone,
account, game file, external server, purchase or JIT configuration is involved.

The positive result is exact operation of a whole tiny software-defined
computer through prepared lookups. Hardware-free operation, real AAA gameplay,
10% phone use, maximum graphics, 120 FPS and five-hour heat remain unachieved.
The next justified research question is whether larger useful subsystems admit
compact exact reusable transitions. This experiment supplies no claim that they
do, and selects no new implementation or gameplay architecture by itself.
