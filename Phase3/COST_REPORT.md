# Resource and cost accounting

No resources were purchased, rented, deployed to a paid account or charged.
Experiments use the already available Mac/iPhone. Incremental rental spend is
zero; hardware ownership, electricity, battery wear and connectivity still
have real but unmetered cost. Telegram storage is not a CPU/GPU budget.

The local interpreter has no recurring service GPU rental but consumes phone
CPU/display/memory and any storage/network transfer. Remote gaming consumes
worker CPU/RAM/GPU/encoder, disk, egress, idle capacity, orchestration and licenses.
Those costs cannot disappear inside a stored engine file.

Illustrative planning only: one session per GPU at an assumed $0.89/GPU-hour,
not a selected/available gaming host. The provider's public RTX4090 page
currently shows a $0.89 headline and conflicting lower figures elsewhere;
capacity, Windows/graphics/encoder access and game use are unqualified.
No price is a booked quote or recommendation.
[Public provider page](https://www.runpod.io/gpu-models/rtx-4090).

| Concurrent users | Assumed GPUs | GPU-only $/hour | Five-hour GPU-only session total |
|---|---:|---:|---:|
|1|1|0.89|4.45|
|10|10|8.90|44.50|
|100|100|89.00|445.00|
|1000|1000|890.00|4450.00|

These numbers exclude bandwidth, storage, CPU extras, orchestration, support,
idle time, tax, licensing and payment fees. At an assumed10Mbit/s media rate,
one session transfers approximately4.5GB/hour before protocol overhead.
At1000 simultaneous sessions that is10Gbit/s and4.5TB/hour. These are arithmetic
scenarios, not observed WAN traffic. The measured original test scene is smaller.

HALLOW's operator would need to fund capacity and choose a sustainable business
model; the customer must not supply a server. No operator budget or subsidy
is available in this session. Local graphics/cloud sharing cannot be advertised
as free AAA capacity. Admission control, warm assets and idle shutdown deserve
measurements before GPU sharing or fleet extrapolation.
