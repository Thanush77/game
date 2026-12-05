# Native frame and power budget

The creator authorized native iPhone JSNOW execution on 5 November 2026.
Telegram remains storage. The physical phone CPU/GPU execute this renderer.
This implementation uses public UIKit, Foundation, QuartzCore and Metal APIs.

`PreparedMetalSurface.mm` applies `PreparedFrameBudget.h` to actual drawable
presentation. The requested ceiling defaults to120FPS and can be changed using
`jn_prepared_metal_surface_set_frame_limit(1..120)`. The screen's maximum,
OS thermal state and Low Power Mode constrain the effective ceiling:

| OS state | Ceiling policy |
|---|---|
| Nominal | Requested rate, limited by screen and120 |
| Fair | At most60FPS |
| Serious | At most30FPS |
| Critical or unrecognized | At most15FPS |
| Low Power Mode | At most60FPS, retaining a stricter thermal ceiling |

Reductions take effect on the next presentation; the display-link request is
updated on the main thread. A higher ceiling requires30continuous monotonic
seconds with the same recovered candidate. A changed candidate, renewed heat
pressure or a backwards clock restarts/cancels recovery. This hysteresis avoids
immediately requesting the previous high load as soon as the state improves.

The ceiling applies even to uncapped `Present(0)`. Metal's minimum presentation
duration and the bounded drawable pool backpressure the synchronous game path.
This does not cancel already submitted work or independently govern non-render
threads. The native presentation worker condition-waits when the app is inactive,
and wakes on foreground/detach; its display clock is paused while inactive or
detached. Existing GPU completion waits remain to protect shared resource lifetime.

Reports retain the raw drawable timing fields and add requested/effective FPS,
last thermal/low-power state, reduction/recovery counts and policy description.
These are policy/state observations, not temperature, watts or proof of cooling.
The thermal system/display may also override the requested rate. Caps can reduce
FPS and do not establish120FPS, zero heat or long-session AAA qualification.

The current graphics backend still has a fixed800x600 presentation subset.
ARM64 compilation plus the focused policy check are recorded in
`Reports/local/jsnow-m6-20261105/frame-budget-v1/receipt.json`. This source has
not been installed or tested under a sustained actual AAA workload.

Apple describes [thermal-state-driven workload adaptation](https://developer.apple.com/videos/play/wwdc2018/612/)
and [game power/performance tradeoffs](https://developer.apple.com/videos/play/meet-with-apple/242/).
Those techniques guide this policy; they do not provide this project's results.
