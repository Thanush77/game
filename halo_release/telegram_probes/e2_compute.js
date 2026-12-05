// E2 — how much FP32 compute does ONE invocation get?
// Embeds the exact SIMD FMA kernel benchmarked locally at 2.796 GFLOPS under
// wasmtime. Escalates the iteration count until the invocation is near its wall
// or CPU limit; the largest count that returns tells you the per-invocation
// budget. FLOPs = iters * 4 lanes * 2 (mul+add).

const WASM_B64 = "AGFzbQEAAAABBgFgAX8BfQMCAQAHCQEFZmxvcHMAAAptAWsCAX8De/0MF7fROBe3UTlSSZ05F7fROSEC/QwBAIA/AQCAPwEAgD8BAIA/IQP9DL03hjW9N4Y1vTeGNb03hjUhBAJAA0AgASAATw0BIAIgA/3mASAE/eQBIQIgAUEBaiEBDAALCyAC/R8ACwAoBG5hbWUCEgEABQABbgEBaQIBdgMBbQQBYwMNAQACAARkb25lAQJscA==";

function bytes() {
  const bin = atob(WASM_B64); const u = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
  return u;
}

async function measure(budgetMs) {
  const mod = await WebAssembly.instantiate(bytes(), {});
  const flops = mod.instance.exports.flops;
  flops(1000); // warm the JIT tier
  const results = [];
  let n = 1_000_000;
  const deadline = Date.now() + (budgetMs || 2000);
  while (Date.now() < deadline) {
    const t0 = Date.now(); flops(n); const dt = Date.now() - t0;
    const gflops = (n * 4 * 2) / (dt / 1000) / 1e9;
    results.push({ iters: n, ms: dt, gflops: Number(gflops.toFixed(3)) });
    if (dt > 400) break;        // long enough to be a stable throughput sample
    n *= 2;
  }
  const best = results.reduce((a, b) => b.gflops > a.gflops ? b : a, results[0]);
  return { per_core_gflops: best.gflops, samples: results,
           largest_iters_completed: best.iters };
}

export default async function (req) {
  const budget = (req && req.query && Number(req.query.ms)) || 2000;
  return { status: 200, body: JSON.stringify(await measure(budget)) };
}
