The iOS CPU backend is not integrated. `RuntimeCoordinator` always reports
that fact and prevents launching GTA V.

`Scripts/run_x64_conformance.py` is the first host execution adapter. It
uses Unicorn 2.1.4 to execute the original Windows x86-64 console fixture
from `Fixtures`, after loading it through the production Swift PE image
mapper. It binds only GetStdHandle, WriteFile and ExitProcess. Unknown
imports and guest faults fail immediately. Execution has an instruction
and time budget. It reports real instructions, output, exit status and
duration; no game metrics are produced.

This host adapter validates the guest image/ABI boundary, not iOS CPU
translation or broad Windows compatibility. A mature Wine-based adapter
and device-compatible CPU backend remain required. See the architecture
decision and test ladder in `Docs/ARCHITECTURE.md`.
