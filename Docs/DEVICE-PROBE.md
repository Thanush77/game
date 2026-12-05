# Native execution probe

**Latest result:** a distinct public debugger allocation plus app RW-alias
method passed inside the compiled probe on the physical iPhone. See
[the sequence and evidence](DEBUGGER-JIT-PROBE.md). The earlier failing
baseline and MAP_JIT results below still apply to those particular methods.

The `RuntimeDeviceProbe` scheme builds a **separate iPhone application**
with no Windows backend, game data, networking code or custom entitlements.
Default builds have no CPU engine. The optional
[interpreter research configuration](INTERPRETER-INVESTIGATION.md) links
Unicorn TCI only for an original, bounded console fixture.
It is preparation for the physical execution-permission gate, not a GTA
player. It uses ordinary automatic development signing when an intended
device and team are selected later.

The baseline C execution test allocates one read/write page, writes original native
instructions returning 42, changes the page to read/execute, and calls it.
It then changes the page back to read/write, rewrites the function to return
43, flushes the instruction cache, restores read/execute and calls again.
No page is requested writable and executable simultaneously. It does not
use MAP_JIT, a private memory-accounting API, an injected entitlement or a
code-signing change. A failed OS operation is recorded and stops the test.

Each stage is saved as JSON before the next potentially fatal operation.
If instruction execution terminates the process, reopening the probe shows
the prior incomplete run. An incomplete report alone does not establish
the cause; pair it with the crash/termination log. Individual run files
remain in Documents, and the UI shares the selected JSON report. The data
contains architecture, hardware model, OS version/build string, page size,
observed debugger flag, API stage/error and actual return values. It does
not include serial numbers, account details, signing identities or game data.

## Build without a phone or signing

```sh
python3 Scripts/generate_project.py
xcodebuild -project PCGameRuntime.xcodeproj -scheme RuntimeDeviceProbe \
  -configuration Debug -sdk iphoneos -destination 'generic/platform=iOS' \
  -derivedDataPath DerivedData -jobs 2 CODE_SIGNING_ALLOWED=NO build
```

Output: `DerivedData/Build/Products/Debug-iphoneos/RuntimeDeviceProbe.app`.
This unsigned artifact cannot simply be installed as a consumer app. A
successful ARM64 build is not a device execution result.

## Reproduce the Mac implementation check

```sh
clang -Wall -Wextra -Werror Scripts/device_probe_host.c \
  RuntimeDeviceProbe/ExecutionProbe.c -o Reports/local/device-probe-host
Reports/local/device-probe-host > Reports/device-probe-mac.json
```

This uses the same C implementation. On the current Intel Mac it actually
executed x86-64 functions returning 42 then 43, and the harness checked
both values. [Recorded result](../Reports/device-probe-mac.json).
That result does not establish ARM64 or iOS permission behavior.

## Physical test, after the user confirms USB connection

The user confirmed the connection and the intended iPhone was identified
on September 27. The September 28 preflight record confirms iPhone 17 Pro
Max, iOS 27.0 (24A437), paired. Developer Mode is enabled, with wired transport
and a connected tunnel. Initial signing attempts rejected the cached account
login. After the user created an Apple Development certificate through Xcode's
Manage Certificates window, the signed build succeeded. The generic profile
initially omitted the intended phone; a later device-specific build registered
it and generated a matching profile. Strict signature verification passed, and
the probe was installed successfully through `devicectl` over USB.

A separate process-service check failed because the installed developer disk
image (16B40) lacks the requested hardware variant, reporting CoreDevice error
12040 and `kAMDMobileImageMounterPersonalizedBundleMissingVariantError`. Refresh
using only the existing local candidates found no newer image. Subsequently,
an official Apple device-support package was downloaded and its package signature
verified. Its unmodified iOS DDI (17B48, CoreDevice 477.39) was supplied to
`devicectl manage ddis update --source-dir ... --no-clean`. Apple's tool accepted
it with compatibility/version checks enabled. The process-service query and
installation then succeeded. The full system-resources package was not installed.
[Update provenance](../Reports/apple-device-support-update.json).

Account authentication, signing and developer-image setup no longer need the
earlier user actions. Execution results are separate from this installation
result. [Redacted evidence](../Reports/iphone17-preflight.json) and
[signature/profile checks](../Reports/probe-signing.json).

For an automated run, explicitly pass `--run-execution-probe` when launching
this separate probe app. It starts the same test once per process when its view
appears. Launching without this argument keeps the manual button and previous
report display. No report is treated as a pass merely because launch succeeds.

The first ordinary launch, and the launch of the updated one-shot build, were
denied by iOS with `FBSOpenApplicationErrorDomain` code 3 (`Security`). Its error
lists an invalid signature, inadequate entitlements or a profile not explicitly
trusted by the user as possible causes. Mac strict signature verification passed
and the profile includes this exact device. The user subsequently ran the probe
and exported its report; USB launch also succeeded. The initial app-trust launch
obstacle is therefore resolved. No trust or signature check was bypassed.

The main `PC Games` app was subsequently signed for the same device, verified
and installed over USB as well. This installation does not change its missing
Windows backend or disabled PLAY state. [Main app signing evidence](../Reports/main-app-signing.json).

### Measured execution results — September 28

| Launch mode | Observed result | Evidence |
|---|---|---|
| Ordinary launch, debugger flag false | FAILED: iOS terminated the process at the generated-code call; `CODESIGNING`, code 2, `Invalid Page` | [Raw probe report](../Reports/probe-iphone-ordinary.json), [crash assessment](../Reports/probe-iphone-ordinary-assessment.json) |
| Started suspended, normal LLDB attachment, debugger flag true | FAILED: `EXC_BAD_ACCESS` code 2 at `mov w0, #42`; the faulting region was `r--` | [Raw probe report](../Reports/probe-iphone-debugger.json), [debugger assessment](../Reports/probe-iphone-debugger-assessment.json) |

Both reports stop at `executionPending`. Its `value: 42` records the expected
value before the call; neither report contains `generatedCodeReturned`. The
saved `RUNNING` status survived process termination or a debugger stop and does
not establish continued execution. The ordinary crash timestamp matches the
probe events. The debugger backtrace points back to the generated function call
at `ExecutionProbe.c:81`. No register, code-signing flag or memory-protection
repair was applied in LLDB. The stopped probe process was killed after collecting
its report and backtrace, and the debugger exited normally.

This rejects this specific mmap/mprotect method for both measured modes on
iPhone18,2 / iOS 27.0 (24A437). It does not establish a result for every code
allocator, MAP_JIT, an interpreter, FEX or Wine. A fresh ordinary launch was
subsequently denied because the phone locked; its copied report was recognized
as the previous debugger run and is not counted as a repeat. The phone was subsequently available, and both modes were repeated in fresh
processes. The ordinary repeat again produced `CODESIGNING: Invalid Page`;
the debugger repeat again stopped at the generated instruction with
`EXC_BAD_ACCESS` code 2 and an `r--` region. Both have distinct run IDs, the
expected debugger flag and no returned values.
[Ordinary repeat](../Reports/probe-iphone-ordinary-repeat-assessment.json) and
[debugger repeat](../Reports/probe-iphone-debugger-repeat-assessment.json).

### Separate MAP_JIT allocation permission check

`--run-jit-allocation-probe` selects a separate, physical-iPhone-only check.
It queries the public `pthread_jit_write_protect_supported_np` API on iOS 17.4+
(hardware support, not permission), requests one page with `mmap`,
`MAP_PRIVATE | MAP_ANON | MAP_JIT` and `PROT_READ | PROT_WRITE | PROT_EXEC`,
and releases it if granted. It never writes instructions, calls a JIT write
callback or executes the page. A successful allocation is explicitly labeled
**execution NOT TESTED**. Every failure records the actual `errno`.
Its reports use `last-jit-allocation-probe.json` and individual run IDs;
`last-execution-probe.json` continues to hold only the baseline method.
Passing both launch flags is rejected rather than silently selecting a mode.

Apple's [JIT callback guidance](https://developer.apple.com/documentation/apple-silicon/porting-just-in-time-compilers-to-apple-silicon)
identifies the public callback API; `pthread_jit_write_protect_np` itself is
unavailable on iOS. Apple's [iOS web-content extension guidance](https://developer.apple.com/documentation/browserenginekit/protecting-code-compiled-just-in-time)
requires JIT entitlements for its supported callback path. Our actual development
signature has `get-task-allow` and identity/team entitlements, without `allow-jit`
or `jit-write-allowlist`. API presence is therefore not evidence that this app
has the necessary permission. No new entitlement or private API is added by
this diagnostic check. The macOS unhardened-runtime exception must not be
assumed to authorize iPhone execution.

The September 28 physical run on iPhone18,2 / iOS 27.0 reported hardware
protection support (`1`) but denied the allocation with `EPERM` (`1`,
Operation not permitted). The debugger flag was false. The actual signed
entitlements were rechecked and remained the same three development keys.
No callback was invoked and no generated code was written or executed.
[Raw allocation report](../Reports/probe-iphone-map-jit.json) and
[permission assessment](../Reports/probe-iphone-map-jit-assessment.json).

### Current architecture gate

The baseline generated-code method failed twice in each launch mode, and
standalone MAP_JIT allocation was denied under the existing signature. This
is an isolated CPU execution-permission blocker for the tested paths, before
FEX/Wine/GTA execution. Repeating the same tests or changing game graphics
settings will not resolve these measured failures.

A permitted code-memory design still needs its own successful physical
execution/rewrite test before FEX integration. A non-JIT interpreter is a
different candidate, requiring an iOS port, Windows ABI integration and actual
throughput measurements; none exists in this app. Ahead-of-time translation
would require a separate compiler and signed native build, including handling
of indirect/dynamic guest code, so it does not establish the requested arbitrary
download-and-play workflow. These alternatives remain research, not a GTA fix.
No private allocator or code-signing modification was adopted.

### Test procedure

1. Identify the intended iPhone, confirm its exact iOS build, and check
   Xcode pairing. If Apple's trust, Developer Mode or Xcode account UI
   requires a user action, explain that specific action. Do not substitute
   another device or request credentials.
2. Select `RuntimeDeviceProbe`, use the user's normal development team,
   and install through Xcode. Inspect the signed app's actual entitlements
   locally. Record only the relevant entitlement names/values; do not
   export certificate, profile or device identifiers.
3. Stop Xcode's run, launch from the phone's Home Screen, tap RUN EXECUTION
   PROBE, and export the report. A reported debugger flag of false is
   necessary for the ordinary-launch comparison; unavailable is unknown.
4. Launch through Xcode with its normal debugger attached, run the probe,
   and export the separate report. If the debugger stops on an execution
   fault, retain the backtrace and last stage. Do not change code-signing
   flags or patch memory protections to make the result pass.
5. For each mode, require both actual returned values, completed rewrite
   and successful release. Record failures as failures for that method
   and mode. Repeat after a fresh process launch; never silently promote
   an attached-debugger result to standalone support.

The tested method is a small W^X allocation/rewrite cycle. It does **not**
validate Madeira's distinct allocation design, FEX translation, ARM64EC
calls, Wine, Direct3D, large code caches, thread safety or sustained
performance. Failure here also does not prove every legitimate execution
approach impossible. Those remain separate gates in
[the device test ladder](LOCAL-GTA-RESEARCH.md#test-method-and-stopping-conditions).
