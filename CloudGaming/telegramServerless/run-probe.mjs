#!/usr/bin/env node
// SPDX-License-Identifier: GPL-3.0-or-later
// One authenticated diagnostic invocation; never deploys or changes a webhook.
import { createHash, randomBytes } from 'node:crypto';
import { existsSync, readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { dirname, resolve } from 'node:path';
import { checksum } from './tgcloud/lib/runtimeProbe.js';

const HERE = dirname(fileURLToPath(import.meta.url));
const ORIGIN = 'https://cloud.telegram.org';
const MAX_RESPONSE_BYTES = 262144;

export function validateResult(value, challenge) {
  if (!value || value.schema !== 'hallow.telegram-runtime-capabilities/1' ||
      value.nonce !== challenge.nonce || value.cpu?.seed !== challenge.seed ||
      value.cpu?.iterations !== 16384 || value.cpu?.checksum !== checksum(challenge.seed) ||
      value.cpu?.allocatedBytes !== 65536 || value.cpu?.byteSum !== 8355840 ||
      typeof value.wasm?.exposed !== 'boolean' || typeof value.wasm?.addVerified !== 'boolean' ||
      typeof value.exposedAPIs?.webGPURequestAdapter !== 'boolean' ||
      typeof value.exposedAPIs?.webCodecsVideoEncoder !== 'boolean' ||
      ['offscreenCanvas', 'nodeProcessGlobal', 'denoProcessCommand', 'bunProcessSpawn']
        .some(key => typeof value.exposedAPIs?.[key] !== 'boolean') ||
      (!value.wasm.exposed && value.wasm.addVerified) ||
      !Number.isFinite(value.cpu?.elapsedMs) || value.cpu.elapsedMs < 0 ||
      value.physicalGPUExecutionVerified !== false || value.windowsGameRuntimeVerified !== false ||
      value.gtaGameplay !== false || value.gtaFPSMeasured !== false) {
    throw new Error('Invalid runtime challenge result');
  }
  return value;
}

export async function boundedJSON(response) {
  const chunks = []; let count = 0;
  for await (const chunk of response.body) {
    count += chunk.byteLength;
    if (count > MAX_RESPONSE_BYTES) throw new Error('Response limit exceeded');
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

function digest(path) {
  return createHash('sha256').update(readFileSync(path)).digest('hex');
}

async function tokenFromOfficialCLI() {
  if (process.env.TGCLOUD_TOKEN) return process.env.TGCLOUD_TOKEN;
  const credentialsAPI = resolve(HERE, 'node_modules/@tgcloud/cli/src/core/credentials.js');
  if (!existsSync(credentialsAPI)) return null;
  // Only the pinned official CLI reads its credential file. Never display it.
  const { peekToken } = await import(pathToFileURL(credentialsAPI).href);
  return peekToken();
}

export async function main(args = process.argv.slice(2)) {
  process.chdir(HERE);
  const run = args.includes('--run');
  if (args.some(x => !['--run'].includes(x))) throw new Error('Only --run is accepted');
  const output = resolve(HERE, 'reports', new Date().toISOString().replace(/[:.]/g, '-'));
  mkdirSync(output, { recursive: true, mode: 0o700 });
  const files = ['run-probe.mjs', 'tgcloud/endpoints/gtaRuntimeCapabilities.js', 'tgcloud/lib/runtimeProbe.js'];
  const receipt = {
    schema: 'hallow.telegram-serverless-attempt/1', atUTC: new Date().toISOString(),
    status: 'INCOMPLETE', sourceSHA256: Object.fromEntries(files.map(p => [p, digest(resolve(HERE, p))])),
    officialOrigin: ORIGIN, remoteExecutionAttempted: false, telegramExecutionObserved: false,
    physicalGPUExecutionVerified: false, gtaGameplay: false, paymentMethodsInvoked: false,
    noCostServiceAccessVerified: false,
    deploymentChanged: false, webhookChanged: false, messagesSent: false,
  };
  const target = resolve(HERE, '../gta/GTA-LEGACY-2845.target.json');
  if (existsSync(target)) receipt.gtaTargetSHA256 = digest(target);
  let code = 2;
  try {
    const capabilitiesReply = await fetch(`${ORIGIN}/capabilities`, {
      redirect: 'error', signal: AbortSignal.timeout(15000),
    });
    const capabilities = await boundedJSON(capabilitiesReply);
    if (!capabilitiesReply.ok || capabilities?.ok !== true || !capabilities.result?.directories) {
      throw new Error('Official capabilities request failed');
    }
    receipt.officialCapabilitiesReachable = true;
    const token = await tokenFromOfficialCLI();
    if (!token) receipt.status = 'SERVERLESS_ACCESS_NOT_LINKED';
    else if (!/^app\d+:[A-Za-z0-9_-]+$/.test(token)) receipt.status = 'INVALID_SERVERLESS_TOKEN_FORMAT';
    else if (!run) { receipt.status = 'PREFLIGHT_COMPLETE_EXECUTION_NOT_REQUESTED'; code = 0; }
    else {
      const challenge = { nonce: randomBytes(16).toString('hex'), seed: randomBytes(4).readUInt32LE() };
      const sources = {
        'endpoints/gtaRuntimeCapabilities': readFileSync(resolve(HERE, files[1]), 'utf8'),
        'lib/runtimeProbe': readFileSync(resolve(HERE, files[2]), 'utf8'),
      };
      const app = token.split(':')[0];
      receipt.remoteExecutionAttempted = true;
      const reply = await fetch(`${ORIGIN}/${app}/manage/run`, {
        method: 'POST', redirect: 'error', signal: AbortSignal.timeout(15000),
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({ module: 'endpoints/gtaRuntimeCapabilities', sources, args: challenge, ctx: {} }),
      });
      const envelope = await boundedJSON(reply);
      receipt.platformHTTPStatus = reply.status;
      if (!reply.ok || envelope?.ok !== true) {
        receipt.status = 'SERVERLESS_INVOCATION_REJECTED';
        // Error bodies and logs are not printed or stored; may contain account data.
      } else {
        const result = validateResult(envelope.result?.result, challenge);
        writeFileSync(resolve(output, 'runtime-result.json'), JSON.stringify(result, null, 2) + '\n', { mode: 0o600 });
        receipt.telegramExecutionObserved = true;
        receipt.status = 'TELEGRAM_CPU_CHALLENGE_VERIFIED_GPU_AND_GTA_UNQUALIFIED';
        code = 0;
      }
    }
  } catch (error) {
    receipt.status = 'FAILED'; receipt.failureType = error.name; code = 1;
  } finally {
    writeFileSync(resolve(output, 'receipt.json'), JSON.stringify(receipt, null, 2) + '\n', { mode: 0o600 });
  }
  console.log(JSON.stringify({ status: receipt.status, telegramExecutionObserved: receipt.telegramExecutionObserved,
                               gtaGameplay: false, receipt: resolve(output, 'receipt.json') }));
  return code;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exitCode = await main();
}
