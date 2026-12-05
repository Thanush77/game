// E1 — what compiled-code features does the isolate expose?
// Pure standard JS + WebAssembly. The only Telegram-specific line is the export
// shape at the bottom; adapt it to the tgcloud handler signature.

function capabilities() {
  const out = {};
  out.wasm = typeof WebAssembly === "object";
  out.wasm_validate = out.wasm && typeof WebAssembly.validate === "function";
  // Minimal module that uses a v128 local -> validates only if SIMD is enabled.
  const simd = new Uint8Array([
    0,97,115,109,1,0,0,0, 1,5,1,96,0,1,123, 3,2,1,0,
    10,10,1,8,0,253,12,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,11
  ]);
  try { out.wasm_simd = out.wasm_validate && WebAssembly.validate(simd); }
  catch (e) { out.wasm_simd = false; }
  out.shared_array_buffer = typeof SharedArrayBuffer !== "undefined"; // threads?
  out.atomics = typeof Atomics !== "undefined";
  out.bigint64 = typeof BigInt64Array !== "undefined";
  out.hardware_concurrency = (typeof navigator !== "undefined" && navigator.hardwareConcurrency) || null;
  out.now_resolution_ms = (() => { const a = Date.now(); let b = a; while (b === a) b = Date.now(); return b - a; })();
  return out;
}

// --- tgcloud handler glue (confirm exact signature against current tgcloud docs) ---
export default async function (req) {
  return { status: 200, body: JSON.stringify(capabilities()) };
}
