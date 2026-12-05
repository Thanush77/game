# Hybrid architecture

Status: HYPOTHETICAL for division of an actual game simulation. The working
remote client already handles local input/media while simulation stays remote;
that is ordinary streaming, not proof that arbitrary AAA computation can be
split between processors.

For HALLOW-native deterministic games, a credible next experiment is to keep
small prediction/UI tasks locally and authoritative simulation remotely.
Checkpoint the exact guest state, runtime version and tick; send versioned
input plus state digests; reject stale baselines; measure correction distance,
local CPU, total energy, bytes and prediction error against pure streaming.
Rollback must preserve saves and tolerate host disappearance.

GTA executables expose no equivalent application-level state API to this code.
Splitting arbitrary Windows processes, GPU command streams and memory across
WAN links needs separate synchronization, graphics and correctness work.
A network call cannot replace every memory access economically. Do not promise
this route for unmodified commercial games.

Choose hybrid only if paired real-device tests improve a concrete metric at
equivalent correctness and quality. Otherwise keep the simpler remote path.
