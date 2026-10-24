# Telegram-hosted GTA runtime capability test

This tests a newly identified route toward the user's requirement: code that
executes on Telegram infrastructure, with game/engine storage there and no game
execution on the iPhone. Cocoon, rented workers and paid resources stay excluded.
The exact GTA target remains Legacy1.0.2845. This is an execution-capability
check for that target, not another game demo or a working AAA engine.

Telegram's [Serverless documentation](https://core.telegram.org/bots/serverless)
describes V8 JavaScript modules running on Telegram servers and an authenticated
management call that executes local modules without deployment. The canonical
documentation and live `https://cloud.telegram.org/capabilities` returned200
over verified HTTPS during this investigation. Earlier claims that Telegram
offered no server-side code execution were too broad: the file API alone does
not offer it, but this separate runtime does.

## Prepared test

The original module performs16384integer steps and a64KiB buffer check, echoes
a fresh challenge, tries one tiny Wasm add function if available and inventories
WebGPU, video encoder and native-process API exposure. It sends no messages,
downloads no game assets, writes no database and requests no GPU adapter.
ArrayBuffer allocation is bounded; this does not search platform quota limits.
No local result can become Telegram execution proof. API exposure does not prove
physical GPU execution, a Windows/x64 runtime or GTA gameplay.

`run-probe.mjs` uses the exact official management protocol inspected in pinned
`@tgcloud/cli`0.2.0. It sends only these two original modules for one private
`/manage/run` invocation, never `/deploy`, migration or webhook changes. TLS is
verified, redirects refused, request timeout15seconds and response bound256KiB.
It checks nonce, CPU checksum, buffer sum and result types before recording an
authenticated Telegram result. Even a passing CPU result leaves GPU, native
runtime and GTA fields false. The CLI reads its own locally saved token; no
phone TDLib session or secret is copied into this project.

## Local commands

```sh
cd CloudGaming/telegramServerless
npm ci --ignore-scripts --no-audit --no-fund
npm test
npm run probe
```

Default `probe` reads the public capabilities endpoint only. Without a linked
Serverless token it returns exit2 / `SERVERLESS_ACCESS_NOT_LINKED`. That is the
actual present result; our module has not yet executed on Telegram.

## Required development access

Telegram requires a separate Serverless CLI token. An existing Saved Messages
login or bot API token does not grant this access. In official
[@BotFather](https://t.me/BotFather), select an owned test bot, enable Serverless,
and get **CLI Access → Access token**. If no bot exists, creating an owned test
bot is a separate account setup step. Feature availability must be checked on
the account. No existing bot, webhook or messages should be replaced.

Enter the token in the official CLI's local masked prompt:

```sh
npm run login
```

The token stays in CLI-managed, ignored `.tgcloud/credentials`. Do not paste it
into chat, commit it or pass it as a command argument. The login helper in
Game2 performs this local link and the read-only preflight; it does not execute
the remote module. This is internal development access; the intended customer
flow remains HALLOW → connect Telegram once → upload → Play.

The reviewed docs do not publish a service price or guarantee free quotas.
The user's no-paid-resources limit remains binding: confirm no-cost feature
access before invoking. No wallet/card/Stars transaction is part of this code.
Once access is linked and no-cost use established, the engineer can run:

```sh
npm run probe:remote
```

## GTA decision after the actual invocation

First establish actual Telegram CPU execution and inspect Wasm/GPU/encoding
exposure. If a GPU API is exposed, test real commands and readback there before
claiming graphics. A64KiB CPU control does not establish AAA throughput.

The documented module surface lists `sdk`, its database/API/HTTP submodules and
project JavaScript. No native Windows/Wine process service, Direct3D driver or
hardware encoder is documented. The native file helper also caps downloads at
20MB, smaller than existing2000MiB GTA parts. These are additional compatibility
and storage-access requirements; they cannot be declared solved by a CPU pass.
Any proposed x64/Wasm or compute renderer needs its own runtime, state, storage,
actual frame production and performance evidence. No existing full GTA install,
server-side GPU execution, >60FPS or iPhone GTA stream is claimed.

Five local controls pass: challenge validation, altered/overclaimed results,
malformed/bounded input, a restricted local V8-like context and bounded/malformed
HTTP replies. They exercise local code and in-memory response bodies; the
restricted context is a test double, not the remote Telegram runtime.
