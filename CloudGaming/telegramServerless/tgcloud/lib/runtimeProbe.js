// SPDX-License-Identifier: GPL-3.0-or-later
// Original bounded diagnostics. No SDK imports, messages, DB writes or downloads.
export function checksum(seed, count = 16384) {
  let value = seed >>> 0;
  for (let i = 0; i < count; i++) value = (Math.imul(value ^ i, 1664525) + 1013904223) >>> 0;
  return value;
}

function callable(object, name) {
  return object != null && typeof object[name] === 'function';
}

export async function probe(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input) ||
      typeof input.nonce !== 'string' || input.nonce.length !== 32 || !/^[0-9a-f]{32}$/.test(input.nonce) ||
      !Number.isInteger(input.seed) || input.seed < 0 || input.seed > 0xffffffff) {
    throw new Error('Expected bounded nonce and uint32 seed');
  }
  const start = Date.now();
  const result = checksum(input.seed);
  const bytes = new Uint8Array(65536);
  let byteSum = 0;
  for (let i = 0; i < bytes.length; i++) {
    bytes[i] = (i ^ input.seed) & 255;
    byteSum = (byteSum + bytes[i]) >>> 0;
  }
  const wasm = { exposed: typeof globalThis.WebAssembly === 'object', addVerified: false };
  if (wasm.exposed && callable(globalThis.WebAssembly, 'instantiate')) {
    try {
      // Our tiny Wasm function: (i32, i32) -> i32.add. Not an x64 emulator.
      const module = new Uint8Array([
        0,97,115,109,1,0,0,0,1,7,1,96,2,127,127,1,127,
        3,2,1,0,7,7,1,3,97,100,100,0,0,10,9,1,7,0,32,0,32,1,106,11,
      ]);
      const compiled = await globalThis.WebAssembly.instantiate(module);
      wasm.addVerified = compiled.instance.exports.add(17, 25) === 42;
    } catch (error) {
      wasm.failureType = String(error?.name || 'Error').slice(0, 64);
    }
  }
  const gpu = globalThis.navigator?.gpu;
  return {
    schema: 'hallow.telegram-runtime-capabilities/1', nonce: input.nonce,
    cpu: { seed: input.seed, iterations: 16384, checksum: result,
           allocatedBytes: bytes.length, byteSum, elapsedMs: Math.max(0, Date.now() - start) },
    wasm,
    exposedAPIs: {
      webGPURequestAdapter: callable(gpu, 'requestAdapter'),
      webCodecsVideoEncoder: typeof globalThis.VideoEncoder === 'function',
      offscreenCanvas: typeof globalThis.OffscreenCanvas === 'function',
      nodeProcessGlobal: typeof globalThis.process === 'object',
      denoProcessCommand: typeof globalThis.Deno?.Command === 'function',
      bunProcessSpawn: typeof globalThis.Bun?.spawn === 'function',
    },
    // Exposure alone never proves a device, renderer, PC runtime or performance.
    physicalGPUExecutionVerified: false, windowsGameRuntimeVerified: false,
    gtaGameplay: false, gtaFPSMeasured: false,
  };
}
