# HaloMesh

A tiny distributed job scheduler, using only the Python standard library (3.9+). A coordinator
splits a range-sum into independent jobs and leases them to workers over TCP. It then adds up
the results and checks the total against the closed form `n(start+end-1)/2`.

## Run it

From this folder:

```sh
# Everything in one go: coordinator here, 4 worker processes, 1 of which crashes mid-job
python3 -m halomesh.demo --workers 4 --crash 1

# Or by hand, in separate terminals
python3 -m halomesh.coordinator --port 5055 --end 10000000 --chunk 250000
python3 -m halomesh.worker --port 5055 --id w1
python3 -m halomesh.worker --port 5055 --id w2

# Tests
python3 -m unittest -v
```

## How it works

- **Wire format** (`protocol.py`): each message is a 4-byte big-endian length followed by a JSON object with a `type` field.
- **Pull scheduling** (`coordinator.py`): a worker sends `hello` and then `request`, and gets back one of these:
  - `job {job_id, start, end}`
  - `wait` (every job is leased but some are unfinished)
  - `shutdown` (every result is in)

  The worker answers a job with `result {job_id, value, elapsed}`. Faster workers ask more often, so they end up taking more jobs.
- **Leases**: a job goes back to the front of the queue if its worker disconnects or misses the deadline (`--lease`). Results are keyed by job id, so a late answer from a stalled worker is ignored rather than counted twice.
- **Clean exit**: after the last result, the coordinator keeps answering `shutdown` until the connected workers leave, then stops.

Results are now bound to a random lease token and the actual connection that
received it. Each integer sum is verified independently before acceptance;
expired, unsolicited, forged, incorrect and duplicate results are rejected.
One connection can hold only one current job. Both coordinator and workers
must use this revised protocol.

Not in scope yet: Telegram, GPUs, authenticated/encrypted network sessions, or
networks beyond this machine. Lease tokens do not replace TLS or worker
authentication. The coordinator binds to `127.0.0.1` by default.
