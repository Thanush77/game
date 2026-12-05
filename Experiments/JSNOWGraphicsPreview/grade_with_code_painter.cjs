// Private evaluation harness. Reads the unmodified local Code Painter checkout;
// no upstream renderer implementation is copied into HALLOW or this source file.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

async function main() {
  const [checkout, output, playwrightModule] = process.argv.slice(2);
  if (!checkout || !output || !playwrightModule) throw Error('checkout output playwright-module required');
  const {chromium} = require(path.resolve(playwrightModule));
  const source = fs.readFileSync(path.join(checkout, 'index.html'), 'utf8');
  const begin = source.indexOf('const GR_DEF =');
  const end = source.indexOf('// a saved picture with the grade on it', begin);
  if (begin < 0 || end <= begin) throw Error('Pinned upstream grade section not found');
  const gradeSource = source.slice(begin, end);
  const preset = {bri: 1, con: 5, sat: -7, hil: -17, sha: 12, hue: 0, vib: 0, glo: 0, haz: 0};
  const flags = ['--disable-gpu', '--disable-gpu-compositing', '--disable-webgl'];
  const browser = await chromium.launch({
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    headless: true, args: flags,
  });
  try {
    const session = await browser.newBrowserCDPSession();
    const gpu = await session.send('SystemInfo.getInfo');
    const page = await browser.newPage();
    // The isolated grade harness needs no network, accounts, main painter,
    // workers, WebGL relief simulation, or source game code.
    await page.route('**/*', route => route.abort());
    await page.setContent('<svg width="0" height="0"><defs id="gradesvg"></defs></svg>');
    await page.addScriptTag({content: `
      const $ = id => document.getElementById(id);
      const clamp01 = v => v < 0 ? 0 : v > 1 ? 1 : v;
      const CAN_BLUR = true;
      ${gradeSource}
      window.__grade = {GRADE, gradeBuild, gradeApply};
    `});
    const checks = await page.evaluate(() => {
      const {GRADE, gradeBuild, gradeApply} = window.__grade;
      const c = document.createElement('canvas'); c.width = 256; c.height = 4;
      const x = c.getContext('2d', {willReadFrequently: true});
      const d = x.createImageData(256, 4);
      for (let n = 0; n < d.data.length; n += 4) {
        d.data[n] = n / 4 % 256; d.data[n + 1] = 128; d.data[n + 2] = 37; d.data[n + 3] = 255;
      }
      x.putImageData(d, 0, 0); GRADE.v = {}; gradeBuild(); gradeApply(x, 0, 0, c.width, c.height);
      const actual = x.getImageData(0, 0, c.width, c.height).data;
      if (!actual.every((v, i) => v === d.data[i])) throw Error('Identity grade changed pixels');
      const webglDisabled = document.createElement('canvas').getContext('webgl') === null;
      if (!webglDisabled) throw Error('Unexpected WebGL availability');
      return {identity_bytes_exact: true, webgl_disabled: webglDisabled};
    });
    await page.evaluate(p => {__grade.GRADE.v = p; __grade.gradeBuild();}, preset);
    const frames = fs.readdirSync(path.join(output, 'input')).filter(x => /^\d{5}\.png$/.test(x)).sort();
    fs.mkdirSync(path.join(output, 'graded'), {recursive: false});
    const timings = [];
    for (const [index, name] of frames.entries()) {
      const input = fs.readFileSync(path.join(output, 'input', name)).toString('base64');
      const result = await page.evaluate(async data => {
        const im = new Image(); im.src = 'data:image/png;base64,' + data; await im.decode();
        const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
        const x = c.getContext('2d', {willReadFrequently: true}); x.drawImage(im, 0, 0);
        const t = performance.now();
        __grade.gradeApply(x, 0, 0, c.width, c.height);
        x.getImageData(0, 0, c.width, c.height); // force deferred raster work before timing ends
        const ms = performance.now() - t;
        return {png: c.toDataURL('image/png').split(',')[1], ms};
      }, input);
      timings.push(result.ms);
      fs.writeFileSync(path.join(output, 'graded', name), Buffer.from(result.png, 'base64'));
      if ((index + 1) % 60 === 0) console.log(`Code Painter: ${index + 1}/${frames.length} frames`);
    }
    const lut = await page.evaluate(() => {
      const n = 33, c = document.createElement('canvas'); c.width = n * n; c.height = n;
      const x = c.getContext('2d', {willReadFrequently: true}); const d = x.createImageData(c.width, c.height);
      for (let b = 0; b < n; b++) for (let g = 0; g < n; g++) for (let r = 0; r < n; r++) {
        const p = ((g * n + b) * n + r) * 4;
        d.data[p] = Math.round(r * 255 / (n - 1)); d.data[p + 1] = Math.round(g * 255 / (n - 1));
        d.data[p + 2] = Math.round(b * 255 / (n - 1)); d.data[p + 3] = 255;
      }
      x.putImageData(d, 0, 0); __grade.gradeApply(x, 0, 0, c.width, c.height);
      return c.toDataURL('image/png').split(',')[1];
    });
    fs.writeFileSync(path.join(output, 'colour-lut33.png'), Buffer.from(lut, 'base64'));
    const receipt = {
      browser: browser.version(), flags, gpu: gpu.gpu, checks, preset,
      upstream_grade_sha256: crypto.createHash('sha256').update(gradeSource).digest('hex'),
      frames: frames.length, grade_and_forced_readback_ms: timings,
      measurement_scope: 'Mac CPU browser grade plus forced readback; excludes image decode, PNG output, clarity and video encoding',
      device_gpu_power_measured: false, iphone_120fps_qualified: false,
    };
    fs.writeFileSync(path.join(output, 'code-painter-receipt.json'), JSON.stringify(receipt, null, 2) + '\n');
    console.log(JSON.stringify({frames: frames.length, checks}));
  } finally { await browser.close(); }
}
main().catch(error => {console.error(error); process.exitCode = 1;});
