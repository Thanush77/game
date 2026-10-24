// SPDX-License-Identifier: GPL-3.0-or-later
// Local control tests only; no Telegram credentials or invocation.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
import { probe } from '../tgcloud/lib/runtimeProbe.js';
import { boundedJSON, validateResult } from '../run-probe.mjs';

const challenge = { nonce: '0123456789abcdef0123456789abcdef', seed: 123456789 };

test('local CPU result validates challenge without claiming remote GPU or GTA', async () => {
  const result = await probe(challenge);
  assert.equal(validateResult(result, challenge), result);
  assert.equal(result.gtaGameplay, false);
  assert.equal(result.physicalGPUExecutionVerified, false);
  assert.equal(result.cpu.byteSum, 8355840);
  assert.equal(result.wasm.addVerified, true);
});

test('nonce, checksum and overclaimed GPU/gameplay results are rejected', async () => {
  const result = await probe(challenge);
  for (const mutated of [
    { ...result, nonce: 'f'.repeat(32) },
    { ...result, cpu: { ...result.cpu, checksum: result.cpu.checksum ^ 1 } },
    { ...result, physicalGPUExecutionVerified: true },
    { ...result, gtaGameplay: true },
  ]) assert.throws(() => validateResult(mutated, challenge));
});

test('unbounded or malformed input is refused', async () => {
  for (const input of [null, [], {}, { ...challenge, seed: -1 }, { ...challenge, seed: 2**32 },
                       { ...challenge, seed: 1.5 }, { ...challenge, nonce: 'a'.repeat(100000) },
                       { ...challenge, nonce: 'a'.repeat(32) + '\n' }]) {
    await assert.rejects(() => probe(input));
  }
});

test('restricted V8 control runs without Node, SDK, wasm or GPU globals', async () => {
  // A local VM control, not an emulation or measurement of the Telegram runtime.
  const source = readFileSync(new URL('../tgcloud/lib/runtimeProbe.js', import.meta.url), 'utf8')
    .replaceAll('export ', '');
  const context = vm.createContext({ WebAssembly: undefined });
  vm.runInContext(`${source}\nglobalThis.testProbe = probe;`, context, { timeout: 1000 });
  const result = await context.testProbe(challenge);
  assert.equal(result.wasm.exposed, false);
  assert.equal(result.exposedAPIs.nodeProcessGlobal, false);
  assert.equal(result.exposedAPIs.webGPURequestAdapter, false);
  assert.equal(result.cpu.checksum, (await probe(challenge)).cpu.checksum);
});

test('oversized and malformed server replies are refused', async () => {
  await assert.rejects(() => boundedJSON(new Response('x'.repeat(262145))));
  await assert.rejects(() => boundedJSON(new Response('invalid-json')));
  assert.deepEqual(await boundedJSON(new Response('{"ok":true}')), { ok: true });
});
