// SALTLINE: a 15 km point-to-point drive. Our own world, car, textures and sound.
import * as THREE from 'three';
import { Sky } from 'three/addons/objects/Sky.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import * as W from './world.js';

const Q = new URLSearchParams(location.search);
const $ = id => document.getElementById(id);
const MOBILE = matchMedia('(pointer: coarse)').matches || /iPhone|iPad|Android/i.test(navigator.userAgent);
const settings = { tod: 'sunset', quality: MOBILE ? 'phone' : 'high', ...(window.claude?.hot?.data ?? {}) };
window.claude?.hot?.snapshot?.(() => ({ tod: settings.tod, quality: settings.quality }));
const QUAL = {
  phone: { refl: true, reflScale: 0.34, pr: Math.min(devicePixelRatio, 1.25), shadow: 2048, bloom: true, grade: true, fineWin: 2, near3d: 150, treeDensity: 0.8, coarseCell: 16, grass: 2200 },
  high:  { refl: true, pr: Math.min(devicePixelRatio, 1.5), shadow: 2048, bloom: true, grade: true, fineWin: 2, near3d: 260, treeDensity: 1, coarseCell: 16, grass: 3500 },
  ultra: { refl: true, pr: Math.min(devicePixelRatio, 2), shadow: 4096, bloom: true, grade: true, fineWin: 2, near3d: 380, treeDensity: 1.25, coarseCell: 12, grass: 6000 },
};
let QS = QUAL[settings.quality] ?? QUAL.high;

// ---------------------------------------------------------------- renderer, scene
const canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: Q.has('shot') });
renderer.setPixelRatio(QS.pr); renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.55;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(60, innerWidth / innerHeight, 0.3, 32000);

// fog with sun-side scattering: extend three's fog chunk (uniforms are attached per material in patch())
const FOG = { fogSunDir: { value: new THREE.Vector3() }, fogSunCol: { value: new THREE.Color() }, fogSkyCol: { value: new THREE.Color() } };
THREE.ShaderChunk.fog_pars_vertex = '#ifdef USE_FOG\n varying float vFogDepth; varying vec3 vFogPos;\n#endif';
THREE.ShaderChunk.fog_vertex = '#ifdef USE_FOG\n vFogDepth = - mvPosition.z; vFogPos = mvPosition.xyz;\n#endif';
THREE.ShaderChunk.fog_pars_fragment = `#ifdef USE_FOG
 uniform vec3 fogColor; varying float vFogDepth; varying vec3 vFogPos; uniform float fogDensity;
 uniform vec3 fogSunDir; uniform vec3 fogSunCol; uniform vec3 fogSkyCol;
#endif`;
THREE.ShaderChunk.fog_fragment = `#ifdef USE_FOG
 float fogF = 1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth );
 float sunA = max(dot(normalize(vFogPos), fogSunDir), 0.0);
 vec3 fc = mix(fogSkyCol, fogColor, 0.6) + fogSunCol * pow(sunA, 6.0);
 gl_FragColor.rgb = mix( gl_FragColor.rgb, fc, fogF );
#endif`;
let patchId = 0;
function patch(mat, extra) {
  const prev = mat.onBeforeCompile, key = 'p' + (patchId++);
  mat.customProgramCacheKey = () => key;
  mat.onBeforeCompile = (sh, r) => { Object.assign(sh.uniforms, FOG); if (extra) extra(sh, r); else prev?.call(mat, sh, r); };
  return mat;
}

// ---------------------------------------------------------------- textures
const loader = new THREE.TextureLoader();
const maxAniso = renderer.capabilities.getMaxAnisotropy();
function tex(name, srgb = true, rep = true) {
  const t = loader.load('tex/' + name, () => bump());
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  if (rep) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = Math.min(8, maxAniso); return t;
}
let loaded = 0; const toLoad = 15; function bump() { loaded++; }
const T = {
  asphC: tex('asphalt_c.jpg'), asphN: tex('asphalt_n.jpg', false), asphR: tex('asphalt_r.jpg', false),
  grass: tex('grass_c.jpg'), rock: tex('rock_c.jpg'), sand: tex('sand_c.jpg'), forest: tex('forest_c.jpg'),
  grassN: tex('grass_n.jpg', false), rockN: tex('rock_n.jpg', false),
  bark: tex('bark_c.jpg'), barkN: tex('bark_n.jpg', false), needles: tex('needles.png', true, false),
  facade: tex('facade_c.jpg'), water: tex('waternormals.jpg', false),
};

// ---------------------------------------------------------------- world data
setLoad('Laying 15 km of road', 0.05);
const road = W.buildRoad();
const grids = W.buildGrids(road);
const N = road.n, L = road.L;
// three coords helpers
const RX = road.x, RY = road.z, RZ = Float32Array.from(road.y, v => -v);
const TX = road.tx, TZ = Float32Array.from(road.ty, v => -v);
const groundH = (X, Z) => W.ground(grids, X, -Z);
// One dense 3 km course (the end of the sunset coast road into the forest climb); ?full=1 keeps the whole 15 km route.
const FULL = new URLSearchParams(location.search).has('full');
const START_S = FULL ? 30 : 5000, FINISH_S = FULL ? L - 60 : 8000;

// ---------------------------------------------------------------- sky, sun, clouds, environment
const sky = new Sky(); sky.scale.setScalar(24000); scene.add(sky);
const sun = new THREE.DirectionalLight(0xffffff, 3); sun.castShadow = true; scene.add(sun, sun.target);
const hemi = new THREE.HemisphereLight(0x9fb8d0, 0x3a3020, 0.25); scene.add(hemi);
const TOD = {
  sunset:  { elev: 3.0, azim: 338, turb: 9, ray: 2.8, mie: 0.009, mieG: 0.9, sun: 0xff9a50, sunI: 4.4, exp: 0.42, fog: 0xd59a78, fogSky: 0x8b93a8, fogD: 0.000105, hemiS: 0x7f8db0, hemiG: 0x3a2a20 },
  golden:  { elev: 11, azim: 255, turb: 4.5, ray: 1.6, mie: 0.004, mieG: 0.82, sun: 0xffd6a0, sunI: 4.2, exp: 0.55, fog: 0xc8b8a4, fogSky: 0x8aa3c0, fogD: 0.00009, hemiS: 0x9fb8d8, hemiG: 0x40382a },
  morning: { elev: 24, azim: 110, turb: 3, ray: 1.2, mie: 0.003, mieG: 0.8, sun: 0xfff0dc, sunI: 4.2, exp: 0.48, fog: 0xb8c6d4, fogSky: 0x9cb4cc, fogD: 0.00008, hemiS: 0xb0c8e0, hemiG: 0x404030 },
};
const sunDir = new THREE.Vector3();
const pmrem = new THREE.PMREMGenerator(renderer);
let envRT = null;
const cloudMat = new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, fog: false, side: THREE.DoubleSide,
  uniforms: { time: { value: 0 }, sunDir: { value: sunDir }, sunCol: { value: new THREE.Color() }, skyCol: { value: new THREE.Color() }, cover: { value: 0.5 } },
  vertexShader: `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position,1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
  fragmentShader: `uniform float time; uniform vec3 sunDir; uniform vec3 sunCol; uniform vec3 skyCol; uniform float cover; varying vec3 vW;
  float h(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7)))*43758.5453); }
  float n(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h(i),h(i+vec2(1,0)),f.x), mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x), f.y); }
  float fbm(vec2 p){ float s=0., a=.5; for(int i=0;i<6;i++){ s+=a*n(p); p=p*2.03+vec2(1.7,9.2); a*=.5; } return s; }
  void main(){
    vec2 p = vW.xz/5200. + vec2(time*0.004, time*0.0015);
    float d = fbm(p) + 0.35*fbm(p*3.1 - 3.0);
    float c = smoothstep(cover, cover+0.35, d);
    float thick = smoothstep(cover, cover+0.6, d);
    vec3 V = normalize(vW - cameraPosition);
    float toSun = max(dot(V, sunDir), 0.);
    vec3 rim = sunCol * (0.6 + 3.2*pow(toSun, 6.0));
    vec3 under = mix(vec3(0.32,0.2,0.28), sunCol*0.9, 0.35 + 0.65*pow(toSun, 2.0));
    vec3 col = mix(rim, under, thick*0.8);
    float dist = length(vW.xz - cameraPosition.xz);
    float a = c * smoothstep(30000., 9000., dist) * 0.92;
    gl_FragColor = vec4(col, a);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`,
});
const clouds = new THREE.Mesh(new THREE.PlaneGeometry(70000, 70000).rotateX(-Math.PI / 2), cloudMat);
clouds.position.y = 2600; clouds.renderOrder = -1; scene.add(clouds);

// A real photographed sunset sky (Poly Haven "Kloppenheim 06 (Pure Sky)", CC0) for the sunset: background, road mirror
// and the light on every material. Its sun is 8 degrees up at 38.4 degrees round the picture; the picture is turned so
// that sun sits where the game's sun is. ?photo=0 goes back to the calculated sky.
const HDR_SUN_PHI = THREE.MathUtils.degToRad(38.4), HDR_SUN_ELEV = 8.0;
let skyHDR = null, skyHDREnv = null;
async function loadSkyHDR() {
  if (Q.get('photo') === '0') return;
  try {
    skyHDR = await new RGBELoader().loadAsync('tex/sky_sunset.hdr');
    skyHDR.mapping = THREE.EquirectangularReflectionMapping;
    skyHDREnv = pmrem.fromEquirectangular(skyHDR);
  } catch (e) { console.error('sky photo', e); skyHDR = null; }
}
function applyTOD(key) {
  const t = TOD[key]; settings.tod = key;
  const photo = key === 'sunset' && skyHDR;
  const e = THREE.MathUtils.degToRad(photo ? HDR_SUN_ELEV : t.elev), a = THREE.MathUtils.degToRad(t.azim);
  sunDir.set(Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e)).normalize();
  const u = sky.material.uniforms;
  u.turbidity.value = t.turb; u.rayleigh.value = t.ray; u.mieCoefficient.value = t.mie; u.mieDirectionalG.value = t.mieG; u.sunPosition.value.copy(sunDir);
  sun.color.set(t.sun); sun.intensity = t.sunI; renderer.toneMappingExposure = t.exp;
  hemi.color.set(t.hemiS); hemi.groundColor.set(t.hemiG);
  scene.fog = new THREE.FogExp2(t.fog, t.fogD);
  FOG.fogSunCol.value.set(t.sun).multiplyScalar(key === 'sunset' ? 0.55 : 0.25); FOG.fogSkyCol.value.set(t.fogSky);
  cloudMat.uniforms.sunCol.value.set(t.sun).multiplyScalar(key === 'sunset' ? 1.4 : 1.1);
  cloudMat.uniforms.skyCol.value.set(t.fogSky); cloudMat.uniforms.cover.value = key === 'morning' ? 0.56 : key === 'sunset' ? 0.42 : 0.5; REFL.wet.value = key === 'morning' ? 0.15 : key === 'golden' ? 0.5 : 1.0;
  // environment lighting from the sky
  const es = new THREE.Scene(); const s2 = new Sky(); s2.scale.setScalar(1000); s2.material.uniforms = THREE.UniformsUtils.clone(u); es.add(s2);
  const gnd = new THREE.Mesh(new THREE.CircleGeometry(600, 32).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: new THREE.Color(t.hemiG).multiplyScalar(2.2) }));
  gnd.position.y = -2; es.add(gnd);
  envRT?.dispose(); envRT = pmrem.fromScene(es, 0, 0.1, 2000); scene.environment = envRT.texture;
  scene.environmentIntensity = (key === 'sunset' ? 1.25 : 1.1) * (Q.has('env') ? +Q.get('env') : 1);
  sky.visible = clouds.visible = !photo; scene.background = null;
  scene.backgroundRotation.set(0, 0, 0); scene.environmentRotation.set(0, 0, 0);
  if (photo) {
    const phiGame = Math.atan2(sunDir.z, sunDir.x), rot = Q.has('skyrot') ? THREE.MathUtils.degToRad(+Q.get('skyrot')) : phiGame - HDR_SUN_PHI;
    scene.background = skyHDR; scene.backgroundRotation.set(0, rot, 0);
    scene.environment = skyHDREnv.texture; scene.environmentRotation.set(0, rot, 0);
    scene.backgroundIntensity = Q.has('skyI') ? +Q.get('skyI') : 1.0; scene.environmentIntensity = Q.has('env') ? +Q.get('env') : 1.0;
  }
  if (Q.has('nosun')) sun.intensity = 0;
}

// ---------------------------------------------------------------- sea
const seaMat = patch(new THREE.MeshStandardMaterial({ color: 0x0a2430, roughness: 0.06, metalness: 0.0, normalMap: T.water, normalScale: new THREE.Vector2(0.35, 0.35) }), (sh) => {
  sh.uniforms.time = seaTime;
  sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_maps>', `
    vec3 mapN = texture2D( normalMap, vNormalMapUv + vec2(time*0.010, time*0.006) ).xyz * 2.0 - 1.0;
    vec3 mapN2 = texture2D( normalMap, vNormalMapUv*0.37 - vec2(time*0.004, -time*0.007) ).xyz * 2.0 - 1.0;
    mapN = normalize(mapN + mapN2); mapN.xy *= normalScale * (1.0 - 0.85 * smoothstep(150., 2500., length(vViewPosition)));
    normal = normalize( tbn * mapN );`).replace('void main() {', 'uniform float time;\nvoid main() {');
});
const seaTime = { value: 0 };
T.water.repeat.set(1600, 1600);
const sea = new THREE.Mesh(new THREE.PlaneGeometry(60000, 60000).rotateX(-Math.PI / 2), seaMat);
sea.position.set(1500, 0, -3000); sea.receiveShadow = true; scene.add(sea);

// ---------------------------------------------------------------- terrain
const terrainUniforms = { fineMin: { value: new THREE.Vector2(1e9, 1e9) }, fineMax: { value: new THREE.Vector2(-1e9, -1e9) } };
function terrainMaterial(coarse) {
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.95, metalness: 0, normalMap: T.grassN, normalScale: new THREE.Vector2(0.8, 0.8) });
  return patch(m, (sh) => {
    Object.assign(sh.uniforms, terrainUniforms, { tGrass: { value: T.grass }, tRock: { value: T.rock }, tSand: { value: T.sand }, tForest: { value: T.forest }, tRockN: { value: T.rockN } });
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float cover; varying float vCover; varying vec3 vW; varying vec3 vNW;')
      .replace('#include <fog_vertex>', '#include <fog_vertex>\n vCover = cover; vW = (modelMatrix * vec4(transformed,1.)).xyz; vNW = normalize(mat3(modelMatrix) * objectNormal);');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
      uniform sampler2D tGrass, tRock, tSand, tForest, tRockN; uniform vec2 fineMin, fineMax; varying float vCover; varying vec3 vW; varying vec3 vNW;
      vec3 tri(sampler2D t, vec3 p, vec3 n, float s){ vec3 b = pow(abs(n), vec3(4.)); b/= (b.x+b.y+b.z);
        return texture2D(t, p.zy/s).rgb*b.x + texture2D(t, p.xz/s).rgb*b.y + texture2D(t, p.xy/s).rgb*b.z; }
      float wRock, wSand;`)
      .replace('#include <map_fragment>', `
      ${coarse ? 'if (vW.x > fineMin.x && vW.x < fineMax.x && vW.z > fineMin.y && vW.z < fineMax.y) discard;' : ''}
      vec2 p = vW.xz;
      float slope = 1.0 - clamp(vNW.y, 0., 1.);
      float macro = texture2D(tSand, p/730.).r;
      vec3 g = mix(texture2D(tGrass, p/9.).rgb, texture2D(tGrass, p/41. + .37).rgb, 0.45) * (0.75 + 0.5*macro);
      vec3 f = mix(texture2D(tForest, p/6.).rgb, texture2D(tForest, p/29.).rgb, 0.4);
      vec3 r = tri(tRock, vW, vNW, 14.) * mix(0.8, 1.1, texture2D(tSand, p/210.).g);
      vec3 s = texture2D(tSand, p/5.).rgb;
      wRock = smoothstep(0.30, 0.52, slope + (macro-0.5)*0.2);
      wSand = (1.0 - smoothstep(3.0, 9.0, vW.y)) * (1.0 - wRock*0.7);
      vec3 col = mix(g, f, smoothstep(0.2, 0.8, vCover));
      col = mix(col, r, wRock); col = mix(col, s, wSand);
      diffuseColor.rgb *= col;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = roughness - wRock*0.12 - wSand*0.05;')
      .replace('#include <normal_fragment_maps>', `
      vec3 mapN = mix(texture2D(normalMap, vW.xz/9.).xyz, texture2D(tRockN, vW.xz/14.).xyz, wRock) * 2.0 - 1.0; mapN.xy *= normalScale;
      vec3 up = normalize(vNW); vec3 tx = normalize(cross(vec3(0.,0.,1.), up)); vec3 tz = cross(up, tx);
      normal = normalize((viewMatrix * vec4(normalize(tx*mapN.x - tz*mapN.y + up*mapN.z), 0.)).xyz);`);
  });
}
const terrainFineMat = terrainMaterial(false), terrainCoarseMat = terrainMaterial(true);

function coverAt(x, y, h) { return W.forestCover(x, y, h, W.roadDist(grids, x, y)); }

function buildCoarse() {
  const c = QS.coarseCell, x0 = W.EXT.x0, y0 = W.EXT.y0;
  const nx = Math.floor((W.EXT.x1 - x0) / c) + 1, ny = Math.floor((W.EXT.y1 - y0) / c) + 1;
  const pos = new Float32Array(nx * ny * 3), cov = new Float32Array(nx * ny), idx = [];
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const x = x0 + i * c, y = y0 + j * c, k = j * nx + i;
    let h = W.ground(grids, x, y); const d = W.roadDist(grids, x, y); if (d < 12) h -= 1.0;
    pos[k * 3] = x; pos[k * 3 + 1] = h; pos[k * 3 + 2] = -y; cov[k] = coverAt(x, y, h);
  }
  for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) { const a = j * nx + i, b = a + 1, d = a + nx, e = d + 1; idx.push(a, b, d, b, e, d); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('cover', new THREE.BufferAttribute(cov, 1));
  g.setIndex(idx); g.computeVertexNormals();
  const m = new THREE.Mesh(g, terrainCoarseMat); m.receiveShadow = true; m.frustumCulled = false; scene.add(m);
}

const TILE = 256, FSTEP = 4, tiles = new Map();
function buildTile(tx, ty) {
  const n = TILE / FSTEP + 1, x0 = tx * TILE, y0 = ty * TILE;
  const H = new Float32Array((n + 2) * (n + 2));
  for (let j = -1; j <= n; j++) for (let i = -1; i <= n; i++) H[(j + 1) * (n + 2) + i + 1] = W.ground(grids, x0 + i * FSTEP, y0 + j * FSTEP);
  const vc = n * n + 4 * n, pos = new Float32Array(vc * 3), nor = new Float32Array(vc * 3), cov = new Float32Array(vc), idx = [];
  let v = 0;
  const put = (i, j, drop) => {
    const h = H[(j + 1) * (n + 2) + i + 1], x = x0 + i * FSTEP, y = y0 + j * FSTEP;
    const gx = (H[(j + 1) * (n + 2) + i + 2] - H[(j + 1) * (n + 2) + i]) / (2 * FSTEP), gy = (H[(j + 2) * (n + 2) + i + 1] - H[j * (n + 2) + i + 1]) / (2 * FSTEP);
    const l = Math.hypot(gx, gy, 1);
    pos[v * 3] = x; pos[v * 3 + 1] = h - drop; pos[v * 3 + 2] = -y; nor[v * 3] = -gx / l; nor[v * 3 + 1] = 1 / l; nor[v * 3 + 2] = gy / l;
    cov[v] = coverAt(x, y, h); return v++;
  };
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) put(i, j, 0);
  for (let j = 0; j < n - 1; j++) for (let i = 0; i < n - 1; i++) { const a = j * n + i, b = a + 1, d = a + n, e = d + 1; idx.push(a, b, d, b, e, d); }
  // skirts hide cracks against the coarse terrain
  const edges = [[0, 0, 1, 0], [n - 1, 0, 0, 1], [n - 1, n - 1, -1, 0], [0, n - 1, 0, -1]];
  for (const [si, sj, di, dj] of edges) {
    let pi = si, pj = sj, prevTop = -1, prevBot = -1;
    for (let k = 0; k < n; k++) {
      const top = pj * n + pi, bot = put(pi, pj, 4);
      if (prevTop >= 0) idx.push(prevTop, prevBot, top, top, prevBot, bot, prevTop, top, prevBot, top, bot, prevBot);
      prevTop = top; prevBot = bot; if (k < n - 1) { pi += di; pj += dj; }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos.subarray(0, v * 3), 3)); g.setAttribute('normal', new THREE.BufferAttribute(nor.subarray(0, v * 3), 3));
  g.setAttribute('cover', new THREE.BufferAttribute(cov.subarray(0, v), 1)); g.setIndex(idx);
  const uv = new Float32Array(v * 2); g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  g.computeBoundingSphere();
  const m = new THREE.Mesh(g, terrainFineMat); m.receiveShadow = true; scene.add(m); return m;
}
let fineKey = '';
function updateFine(cx, cy, force) {
  const r = QS.fineWin, tx = Math.floor(cx / TILE), ty = Math.floor(cy / TILE), key = tx + ',' + ty;
  if (key === fineKey) return;
  const want = [];
  for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) want.push([tx + i, ty + j]);
  let built = 0;
  for (const [a, b] of want) { const k = a + ',' + b; if (!tiles.has(k)) { tiles.set(k, buildTile(a, b)); if (++built >= 2 && !force) return; } }
  // all ready: switch the hole in the coarse terrain to this window, drop tiles outside it
  fineKey = key;
  terrainUniforms.fineMin.value.set((tx - r) * TILE, -(ty + r + 1) * TILE);
  terrainUniforms.fineMax.value.set((tx + r + 1) * TILE, -(ty - r) * TILE);
  for (const [k, m] of tiles) { const [a, b] = k.split(',').map(Number); if (Math.abs(a - tx) > r || Math.abs(b - ty) > r) { scene.remove(m); m.geometry.dispose(); tiles.delete(k); } }
}


// ---------------------------------------------------------------- wet road: live mirror reflection of the scene in the road plane
const REFL = { rt: null, mat: new THREE.Matrix4(), cam: new THREE.PerspectiveCamera(), on: false, wet: { value: 1 }, use: { value: 0 }, roads: [] };
function initReflection() {
  REFL.on = QS.refl;
  if (!REFL.on) return;
  const rs = QS.reflScale ?? 0.5;
  REFL.rt = new THREE.WebGLRenderTarget(Math.round(innerWidth * QS.pr * rs), Math.round(innerHeight * QS.pr * rs), { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  REFL.use.value = 1;
}
const _rp = new THREE.Vector3(), _rn = new THREE.Vector3(), _cw = new THREE.Vector3(), _vw = new THREE.Vector3(), _la = new THREE.Vector3(), _tg = new THREE.Vector3(), _rm = new THREE.Matrix4(), _pl = new THREE.Plane(), _cp = new THREE.Vector4(), _q4 = new THREE.Vector4();
function renderReflection() {
  if (!REFL.on || REFL.wet.value < 0.05) return;
  const i = V.idx, j = Math.min(N - 1, i + 6), k = Math.max(0, i - 6);
  _rp.set(RX[i], RY[i] + 0.01, RZ[i]);
  const g = (RY[j] - RY[k]) / Math.max(1, j - k); _rn.set(-TX[i] * g, 1, -TZ[i] * g).normalize();
  const vcam = REFL.cam; camera.updateMatrixWorld();
  _cw.setFromMatrixPosition(camera.matrixWorld);
  _vw.subVectors(_rp, _cw); if (_vw.dot(_rn) > 0) return;
  _vw.reflect(_rn).negate().add(_rp);
  _rm.extractRotation(camera.matrixWorld);
  _la.set(0, 0, -1).applyMatrix4(_rm).add(_cw);
  _tg.subVectors(_rp, _la).reflect(_rn).negate().add(_rp);
  vcam.position.copy(_vw); vcam.up.set(0, 1, 0).applyMatrix4(_rm).reflect(_rn); vcam.lookAt(_tg);
  vcam.far = camera.far; vcam.updateMatrixWorld(); vcam.projectionMatrix.copy(camera.projectionMatrix);
  REFL.mat.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(vcam.projectionMatrix).multiply(vcam.matrixWorldInverse);
  _pl.setFromNormalAndCoplanarPoint(_rn, _rp).applyMatrix4(vcam.matrixWorldInverse);
  _cp.set(_pl.normal.x, _pl.normal.y, _pl.normal.z, _pl.constant);
  const pm = vcam.projectionMatrix;
  _q4.set((Math.sign(_cp.x) + pm.elements[8]) / pm.elements[0], (Math.sign(_cp.y) + pm.elements[9]) / pm.elements[5], -1, (1 + pm.elements[10]) / pm.elements[14]);
  _cp.multiplyScalar(2 / _cp.dot(_q4));
  pm.elements[2] = _cp.x; pm.elements[6] = _cp.y; pm.elements[10] = _cp.z + 1 - 0.003; pm.elements[14] = _cp.w;
  for (const m of REFL.roads) m.visible = false;
  const small = [grass?.im, rain, skid.geo ? null : null, ...spray, ...smoke].filter(Boolean), wasVis = small.map(o => o.visible);
  for (const o of small) o.visible = false;
  const prevFog = scene.fog; const sa = renderer.shadowMap.autoUpdate; renderer.shadowMap.autoUpdate = false;
  renderer.setRenderTarget(REFL.rt); renderer.clear(); renderer.render(scene, vcam); renderer.setRenderTarget(null);
  renderer.shadowMap.autoUpdate = sa; scene.fog = prevFog;
  for (const m of REFL.roads) m.visible = true;
  small.forEach((o, k) => { o.visible = wasVis[k]; });
}

// ---------------------------------------------------------------- road
const roadMat = patch(new THREE.MeshStandardMaterial({ map: T.asphC, normalMap: T.asphN, roughnessMap: T.asphR, roughness: 1, normalScale: new THREE.Vector2(0.55, 0.55), polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }), (sh) => {
  Object.assign(sh.uniforms, { tRefl: { get value() { return REFL.rt ? REFL.rt.texture : null; } }, reflMat: { value: REFL.mat }, wet: REFL.wet, useRefl: REFL.use, tSand: { value: T.sand }, startS: { value: START_S }, finishS: { value: FINISH_S }, town0: { value: road.segRange.town[0] - 60 }, town1: { value: road.segRange.town[1] + 60 } });
  sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
    uniform sampler2D tSand; uniform float startS, finishS, town0, town1; float mark, shoulder, checker;
    uniform sampler2D tRefl; uniform mat4 reflMat; uniform float wet, useRefl; varying vec3 vRdW; float puddle, damp;`)
    .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
    normal = normalize(mix(normal, normalize(vNormal), clamp(puddle*0.9 + wet*0.45, 0., 1.)));`)
    .replace('#include <opaque_fragment>', `
    { vec3 Vd = normalize(vViewPosition); float cosT = clamp(dot(normal, Vd), 0., 1.);
      float F = 0.02 + 0.98*pow(1.0 - cosT, 5.0);
      float amt = wet * mix(0.35, 1.0, puddle) * (1.0 - shoulder*0.8);
      if (useRefl > 0.5) {
        vec4 rc = reflMat * vec4(vRdW, 1.0);
        vec2 ruv = rc.xy / rc.w + (normal.xz - normalize(vNormal).xz) * 0.05;
        vec3 R = textureLod(tRefl, clamp(ruv, 0.001, 0.999), (1.0 - puddle) * 2.5).rgb;
        R = (any(isnan(R)) || any(isinf(R))) ? vec3(0.0) : min(R, vec3(30.0));
        outgoingLight = mix(outgoingLight, R, clamp(F * amt * 1.6 + wet * (0.16 + puddle * 0.55), 0., 0.92));
      }
      outgoingLight = min(outgoingLight, vec3(40.0));
    }
    #include <opaque_fragment>`)
    .replace('#include <map_fragment>', `
    float u = vMapUv.x*4.0, v = vMapUv.y*4.0, au = abs(u);
    vec3 a = texture2D(map, vMapUv).rgb;
    a *= mix(0.92, 1.08, texture2D(map, vMapUv*0.071).r*1.6);
    float wear = exp(-pow((au-1.05)/0.35,2.)) + exp(-pow((au-2.55)/0.35,2.)) ;
    a *= 1.0 - 0.10*wear;
    float inTown = step(town0, v) * step(v, town1);
    float edge = smoothstep(3.52,3.56,au) * (1.-smoothstep(3.70,3.74,au));
    float centre = (1.-smoothstep(0.06,0.09,au)) * step(fract(v/12.), mix(0.25, 1.0, inTown));
    mark = max(edge, centre);
    vec3 paint = mix(vec3(0.80), vec3(0.85,0.62,0.12), inTown*(1.-step(0.2,au)));
    float worn = texture2D(map, vMapUv*vec2(3.,0.5)).g; paint *= mix(0.75, 1.0, worn);
    shoulder = smoothstep(4.0, 4.15, au);
    vec3 grav = texture2D(tSand, vec2(u,v)/3.).rgb*0.75;
    vec3 curb = vec3(0.55,0.55,0.53) * (0.85+0.3*texture2D(tSand, vec2(u,v)/2.).r);
    vec3 sh = mix(grav, curb, inTown);
    float sq = step(0.5, fract(u*0.5)) ; float sq2 = step(0.5, fract(v*0.5));
    checker = (step(startS, v)*step(v, startS+2.0) + step(finishS, v)*step(v, finishS+2.0)) * (1.-shoulder);
    vec3 chk = vec3(abs(sq - sq2))*0.82 + 0.03;
    vec3 col = mix(a, paint, mark*(1.-shoulder));
    col = mix(col, sh, shoulder); col = mix(col, chk, checker);
    // repair patches: newer, darker asphalt in blocks, with a sealed seam round each
    vec2 pcell = vec2(floor(u*0.55 + 0.5), floor(v/7.0));
    float ph = fract(sin(dot(pcell, vec2(12.9898, 78.233))) * 43758.5453);
    vec2 pf = vec2(fract(u*0.55 + 0.5), fract(v/7.0));
    float pin = step(0.07, pf.x)*step(pf.x, 0.93)*step(0.08, pf.y)*step(pf.y, 0.08 + 0.35 + ph*0.5);
    float pout = step(0.05, pf.x)*step(pf.x, 0.95)*step(0.06, pf.y)*step(pf.y, 0.10 + 0.35 + ph*0.5);
    float patchm = step(0.78, ph) * pin * (1. - shoulder) * (1. - checker);
    float seam = step(0.78, ph) * (pout - pin) * (1. - shoulder);
    col = mix(col, col*0.62 + vec3(0.008), patchm*(1. - mark*0.7)); col *= 1.0 - 0.55*seam;
    // cracks: thin dark tar-sealed lines that wander along and across the lane
    float cn = texture2D(roughnessMap, vMapUv*vec2(0.35, 0.09)).r + 0.5*texture2D(map, vMapUv*vec2(0.9, 0.31)).g;
    float crack = (1. - smoothstep(0.0, 0.018, abs(fract(cn*3.0) - 0.5))) * smoothstep(0.55, 0.75, texture2D(map, vMapUv*0.021 + 0.7).r) * (1. - shoulder) * (1. - mark);
    col *= 1.0 - 0.6*crack;
    // oil and rubber down the middle of each lane
    float oil = exp(-pow((au - 1.8)/0.45, 2.)) * smoothstep(0.35, 0.8, texture2D(map, vMapUv*vec2(0.5, 0.08)).b) * (1. - shoulder);
    col *= 1.0 - 0.18*oil;
    float pn = texture2D(map, vMapUv*0.045 + 0.31).r + 0.6*texture2D(roughnessMap, vMapUv*0.11).r + patchm*0.25 + crack*0.5;
    puddle = smoothstep(0.45, 0.82, pn*0.75 + wear*0.22) * wet * (1.0 - shoulder);
    damp = wet;
    col *= mix(1.0, 0.45, damp*(1.0 - mark*0.4)); col *= 1.0 - puddle*0.35;
    diffuseColor.rgb = col;`)
    .replace('#include <roughnessmap_fragment>', `
    vec4 texelRoughness = texture2D( roughnessMap, vRoughnessMapUv );
    float roughnessFactor = mix(texelRoughness.g, 0.55, mark) ; roughnessFactor = mix(roughnessFactor, 0.92, shoulder);
    roughnessFactor = mix(roughnessFactor, roughnessFactor*0.35, damp); roughnessFactor = mix(roughnessFactor, 0.06, puddle);`);
  sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vRdW;').replace('#include <fog_vertex>', '#include <fog_vertex>\n vRdW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
});
function buildRoadMesh() {
  const U = [-5.6, -4.3, -4.0, -2.0, 0, 2.0, 4.0, 4.3, 5.6], DZ = [-0.12, -0.03, 0, 0, 0, 0, 0, -0.03, -0.12];
  const CH = 400;
  for (let c0 = 0; c0 < N - 1; c0 += CH) {
    const c1 = Math.min(N - 1, c0 + CH), pos = [], uv = [], idx = [];
    let row = 0;
    for (let i = c0; i <= c1; i += 2) {
      const lx = TZ[i], lz = -TX[i];   // left vector in three coords
      for (let k = 0; k < U.length; k++) { pos.push(RX[i] + lx * U[k], RY[i] + DZ[k], RZ[i] + lz * U[k]); uv.push(U[k] / 4, i / 4); }
      if (row > 0) for (let k = 0; k < U.length - 1; k++) { const a = (row - 1) * U.length + k, b = a + 1, d = a + U.length, e = d + 1; idx.push(a, d, b, b, d, e); }
      row++;
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    g.setIndex(idx); g.computeVertexNormals(); g.computeTangents?.();
    const m = new THREE.Mesh(g, roadMat); m.receiveShadow = true; scene.add(m); REFL.roads.push(m);
  }
}

// guardrails where the land drops away, delineator posts, start/finish gantries
function buildRoadside() {
  const railMat = patch(new THREE.MeshStandardMaterial({ color: 0xb8bcc0, metalness: 0.85, roughness: 0.38 }));
  const postMat = patch(new THREE.MeshStandardMaterial({ color: 0x6d6f72, metalness: 0.7, roughness: 0.5 }));
  const pos = [], idx = []; const posts = [];
  for (const side of [1, -1]) {
    let run = false, prev = -1;
    for (let i = 0; i < N; i += 2) {
      const lx = TZ[i] * side, lz = -TX[i] * side;
      const drop = RY[i] - groundH(RX[i] + lx * 9, RZ[i] + lz * 9);
      const want = drop > 1.6 && road.seg[i] !== 2;
      if (want) {
        const u = 5.4, bx = RX[i] + lx * u, bz = RZ[i] + lz * u, y = RY[i] - 0.1;
        const prof = [[0, 0.52], [0.06, 0.6], [0.02, 0.68], [0.06, 0.76], [0, 0.84]];
        const base = pos.length / 3;
        for (const [o, h] of prof) pos.push(bx + lx * o, y + h, bz + lz * o);
        if (run && prev >= 0) for (let k = 0; k < prof.length - 1; k++) { const a = prev + k, b = a + 1, d = base + k, e = d + 1; idx.push(a, d, b, b, d, e, a, b, d, b, e, d); }
        run = true; prev = base;
        if (i % 4 === 0) posts.push([bx - lx * 0.12, y, bz - lz * 0.12, Math.atan2(TX[i], TZ[i])]);
      } else { run = false; prev = -1; }
    }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  const rail = new THREE.Mesh(g, railMat); rail.castShadow = true; rail.receiveShadow = true; scene.add(rail);
  const pg = new THREE.BoxGeometry(0.1, 0.95, 0.14).translate(0, 0.42, 0);
  const pm = new THREE.InstancedMesh(pg, postMat, posts.length); const M = new THREE.Matrix4(), q = new THREE.Quaternion();
  posts.forEach((p, k) => { q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), p[3]); M.compose(new THREE.Vector3(p[0], p[1], p[2]), q, new THREE.Vector3(1, 1, 1)); pm.setMatrixAt(k, M); });
  pm.castShadow = true; scene.add(pm);
  // delineators every 50 m
  const dl = [];
  for (let i = 0; i < N; i += 50) for (const side of [1, -1]) { const lx = TZ[i] * side, lz = -TX[i] * side; dl.push([RX[i] + lx * 6.1, RY[i] - 0.15, RZ[i] + lz * 6.1, Math.atan2(TX[i], TZ[i])]); }
  const dg = new THREE.BoxGeometry(0.12, 1.0, 0.12).translate(0, 0.5, 0);
  const dm = new THREE.InstancedMesh(dg, patch(new THREE.MeshStandardMaterial({ color: 0xe8e8e4, roughness: 0.6 })), dl.length);
  dl.forEach((p, k) => { q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), p[3]); M.compose(new THREE.Vector3(p[0], p[1], p[2]), q, new THREE.Vector3(1, 1, 1)); dm.setMatrixAt(k, M); });
  dm.castShadow = true; scene.add(dm);
  const rg = new THREE.BoxGeometry(0.13, 0.12, 0.13).translate(0, 0.85, 0);
  const rm = new THREE.InstancedMesh(rg, new THREE.MeshStandardMaterial({ color: 0x331100, emissive: 0xff6a10, emissiveIntensity: 0.6 }), dl.length);
  for (let k = 0; k < dl.length; k++) { dm.getMatrixAt(k, M); rm.setMatrixAt(k, M); } scene.add(rm);
  gantry(START_S + 1, 'SALTLINE  ·  START'); gantry(FINISH_S + 1, 'FINISH');
}
function bannerTex(text) {
  const c = document.createElement('canvas'); c.width = 1024; c.height = 128; const x = c.getContext('2d');
  x.fillStyle = '#0d1116'; x.fillRect(0, 0, 1024, 128); x.fillStyle = '#f2efe8'; x.font = '700 78px "Saira Condensed", Arial Narrow, sans-serif';
  x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, 512, 68);
  for (let i = 0; i < 32; i++) { x.fillStyle = i % 2 ? '#f2efe8' : '#0d1116'; x.fillRect(i * 32, 0, 32, 10); x.fillStyle = i % 2 ? '#0d1116' : '#f2efe8'; x.fillRect(i * 32, 118, 32, 10); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}
function gantry(s, text) {
  const i = Math.round(s), g = new THREE.Group(), lx = TZ[i], lz = -TX[i];
  const steel = patch(new THREE.MeshStandardMaterial({ color: 0x2b2f35, metalness: 0.8, roughness: 0.4 }));
  for (const sd of [1, -1]) { const p = new THREE.Mesh(new THREE.BoxGeometry(0.4, 6.4, 0.4), steel); p.position.set(sd * 6.6, 3.2, 0); p.castShadow = true; g.add(p); }
  const beam = new THREE.Mesh(new THREE.BoxGeometry(13.6, 1.3, 0.35), [steel, steel, steel, steel, patch(new THREE.MeshStandardMaterial({ map: bannerTex(text), emissive: 0xffffff, emissiveMap: bannerTex(text), emissiveIntensity: 0.25, roughness: 0.6 })), patch(new THREE.MeshStandardMaterial({ map: bannerTex(text), roughness: 0.6 }))]);
  beam.position.y = 6.1; beam.castShadow = true; g.add(beam);
  g.position.set(RX[i], RY[i] - 0.1, RZ[i]); g.rotation.y = Math.atan2(TX[i], TZ[i]) + Math.PI; scene.add(g);
}

// ---------------------------------------------------------------- town
function buildTown() {
  const [a, b] = road.segRange.town, rng = W.mulberry(42);
  const pos = [], uv = [], idx = [], rpos = [], ridx = [];
  const lamps = [];
  const quad = (P, U, arr, ia, uva) => { const o = arr.length / 3; P.forEach(p => arr.push(...p)); if (uva) U.forEach(u => uva.push(...u)); ia.push(o, o + 1, o + 2, o, o + 2, o + 3); };
  for (const side of [1, -1]) {
    let s = a - 60;
    while (s < b + 60) {
      const w = 9 + rng() * 7, dpt = 8 + rng() * 6, fl = 2 + Math.floor(rng() * 3), h = fl * 3.2, off = 12.5 + rng() * 2.5;
      const i = Math.round(s + w / 2); if (i >= N) break;
      const fx = TX[i], fz = TZ[i], lx = TZ[i] * side, lz = -TX[i] * side;
      const cx = RX[i] + lx * (off + dpt / 2), cz = RZ[i] + lz * (off + dpt / 2), y0 = RY[i] - 3, y1 = RY[i] - 0.2 + h;
      const hx = w / 2, hz = dpt / 2;
      const C = (u, v, y) => [cx + fx * u + lx * v, y, cz + fz * u + lz * v];
      const faces = [[[-hx, -hz], [hx, -hz], w], [[hx, -hz], [hx, hz], dpt], [[hx, hz], [-hx, hz], w], [[-hx, hz], [-hx, -hz], dpt]];
      const tint = rng();
      for (const [p0, p1, len] of faces) {
        const uo = Math.floor(rng() * 4) * 0.25;
        quad([C(p0[0], p0[1], y0), C(p1[0], p1[1], y0), C(p1[0], p1[1], y1), C(p0[0], p0[1], y1)], [[uo, -0.25 + tint * 0.001], [uo + len / 12.8, -0.25], [uo + len / 12.8, (y1 - y0) / 12.8 - 0.25], [uo, (y1 - y0) / 12.8 - 0.25]], pos, idx, uv);
      }
      // gabled roof
      const rh = 2.2 + rng() * 1.2, ry = y1;
      quad([C(-hx - .3, -hz - .3, ry), C(hx + .3, -hz - .3, ry), C(hx + .3, 0, ry + rh), C(-hx - .3, 0, ry + rh)], null, rpos, ridx);
      quad([C(hx + .3, hz + .3, ry), C(-hx - .3, hz + .3, ry), C(-hx - .3, 0, ry + rh), C(hx + .3, 0, ry + rh)], null, rpos, ridx);
      for (const sx of [-hx, hx]) { const o = rpos.length / 3; [C(sx, -hz, ry), C(sx, hz, ry), C(sx, 0, ry + rh)].forEach(p => rpos.push(...p)); ridx.push(o, o + 1, o + 2, o, o + 2, o + 1); }
      s += w + 1 + rng() * 6;
    }
    for (let s2 = a; s2 < b; s2 += 32) { const i = Math.round(s2), lx = TZ[i] * side, lz = -TX[i] * side; lamps.push([RX[i] + lx * 6.3, RY[i] - 0.1, RZ[i] + lz * 6.3, Math.atan2(TX[i], TZ[i]) + (side > 0 ? Math.PI / 2 : -Math.PI / 2)]); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
  const m = new THREE.Mesh(g, patch(new THREE.MeshStandardMaterial({ map: T.facade, roughness: 0.85, side: THREE.DoubleSide, color: 0xcfc6b8 }))); m.castShadow = m.receiveShadow = true; scene.add(m);
  const rg = new THREE.BufferGeometry(); rg.setAttribute('position', new THREE.Float32BufferAttribute(rpos, 3)); rg.setIndex(ridx); rg.computeVertexNormals();
  const rm = new THREE.Mesh(rg, patch(new THREE.MeshStandardMaterial({ color: 0x8a3b24, roughness: 0.75, side: THREE.DoubleSide }))); rm.castShadow = rm.receiveShadow = true; scene.add(rm);
  // street lamps
  const pole = new THREE.CylinderGeometry(0.07, 0.1, 7, 8).translate(0, 3.5, 0);
  const arm = new THREE.BoxGeometry(0.08, 0.08, 1.6).translate(0, 7, -0.8);
  const head = new THREE.BoxGeometry(0.3, 0.12, 0.6).translate(0, 6.95, -1.5);
  const steel = patch(new THREE.MeshStandardMaterial({ color: 0x3a3d42, metalness: 0.7, roughness: 0.45 }));
  const glow = new THREE.MeshStandardMaterial({ color: 0x222222, emissive: 0xffc27a, emissiveIntensity: settings.tod === 'sunset' ? 14 : 1 });
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1);
  for (const [geo, mat] of [[pole, steel], [arm, steel], [head, glow]]) {
    const im = new THREE.InstancedMesh(geo, mat, lamps.length);
    lamps.forEach((p, k) => { q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), p[3]); M.compose(new THREE.Vector3(p[0], p[1], p[2]), q, one); im.setMatrixAt(k, M); });
    im.castShadow = mat !== glow; scene.add(im);
  }
}

// ---------------------------------------------------------------- trees
function pineGeometry() {
  const trunk = new THREE.CylinderGeometry(0.12, 0.32, 1, 7, 1, true).translate(0, 0.5, 0);
  const cards = [], rng = W.mulberry(5);
  const H = 1, whorls = 9;
  for (let w = 0; w < whorls; w++) {
    const t = w / (whorls - 1), y = 0.25 + t * 0.72, len = 0.42 * (1 - t) + 0.08, n = 5;
    for (let k = 0; k < n; k++) {
      const a = (k / n) * Math.PI * 2 + rng() * 0.8 + w;
      const p = new THREE.PlaneGeometry(len, len * 0.55, 1, 1);
      p.translate(len / 2, 0, 0); p.rotateX(Math.PI / 2 - 0.15); p.rotateZ(-0.35 - rng() * 0.25); p.rotateY(a); p.translate(0, y, 0);
      cards.push(p);
    }
    // a vertical card for density
    const v = new THREE.PlaneGeometry(len * 1.6, len * 0.9); v.rotateY(w * 1.1); v.translate(0, y + 0.02, 0); cards.push(v);
  }
  const canopy = mergeGeos(cards);
  // canopy uv: planes come with uv 0..1 already. Squash needle texture rows: fine.
  return { trunk, canopy };
}
function mergeGeos(list) {
  let vc = 0, ic = 0; for (const g of list) { vc += g.attributes.position.count; ic += g.index.count; }
  const pos = new Float32Array(vc * 3), nor = new Float32Array(vc * 3), uv = new Float32Array(vc * 2), idx = new Uint32Array(ic); let vo = 0, io = 0;
  for (const g of list) { pos.set(g.attributes.position.array, vo * 3); nor.set(g.attributes.normal.array, vo * 3); uv.set(g.attributes.uv.array, vo * 2); for (let k = 0; k < g.index.count; k++) idx[io + k] = g.index.array[k] + vo; vo += g.attributes.position.count; io += g.index.count; }
  const m = new THREE.BufferGeometry(); m.setAttribute('position', new THREE.BufferAttribute(pos, 3)); m.setAttribute('normal', new THREE.BufferAttribute(nor, 3)); m.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); m.setIndex(new THREE.BufferAttribute(idx, 1)); return m;
}
const treeU = { nearD: { value: 260 } };
function fadeVS(sh) {
  // hide instances on the wrong side of the near/far switch distance, with a short dithered overlap
  sh.uniforms.nearD = treeU.nearD;
}
function buildTrees() {
  const BOOST = FULL ? 1 : 2, rng = W.mulberry(99), dens = QS.treeDensity * BOOST, items = [];
  // the course's box (map coordinates), 500 m around it: full density inside, the usual density outside
  let bx0 = 1e9, bx1 = -1e9, by0 = 1e9, by1 = -1e9;
  for (let i = Math.max(0, Math.floor(START_S)); i < Math.min(N, Math.ceil(FINISH_S)); i += 5) { bx0 = Math.min(bx0, RX[i]); bx1 = Math.max(bx1, RX[i]); by0 = Math.min(by0, -RZ[i]); by1 = Math.max(by1, -RZ[i]); }
  const inCourse = (x, y) => x > bx0 - 500 && x < bx1 + 500 && y > by0 - 500 && y < by1 + 500;
  const step = 7.5 / Math.sqrt(dens);
  const C = grids.coarse;
  for (let y = W.EXT.y0; y < W.EXT.y1; y += step) for (let x = W.EXT.x0; x < W.EXT.x1; x += step) {
    const px = x + (rng() - 0.5) * step * 0.9, py = y + (rng() - 0.5) * step * 0.9;
    if (BOOST > 1 && !inCourse(px, py) && rng() > 1 / BOOST) continue;
    const d = W.roadDist(grids, px, py); if (d > 440 || d < 11) { rng(); continue; }
    const h = W.ground(grids, px, py); if (h < 3) continue;
    const f = W.forestCover(px, py, h, d), r = rng();
    const p = f > 0.15 ? 0.15 + 0.8 * f : (W.townMask(px, py) > 0.3 ? 0.0 : 0.035);
    if (r > p) continue;
    // slope check
    const gx = W.ground(grids, px + 3, py) - h, gy = W.ground(grids, px, py + 3) - h; if (Math.hypot(gx, gy) / 3 > 0.75) continue;
    const ht = (f > 0.15 ? 15 : 10) * (0.7 + rng() * 0.6);
    items.push([px, h - 0.3, -py, ht, rng() * 6.283, 0.85 + rng() * 0.3]);
  }
  // 3D near trees per tile + one global billboard set for distance
  const { trunk, canopy } = pineGeometry();
  const barkMat = patch(new THREE.MeshStandardMaterial({ map: T.bark, normalMap: T.barkN, roughness: 0.9 }), (sh) => { fadeVS(sh); treeShader(sh, false); });
  const needleMat = patch(new THREE.MeshStandardMaterial({ map: T.needles, alphaTest: 0.45, side: THREE.DoubleSide, roughness: 0.85, color: 0xc8d8c0 }), (sh) => { fadeVS(sh); treeShader(sh, false); });
  const byTile = new Map();
  for (const it of items) { const k = Math.floor(it[0] / TILE) + ',' + Math.floor(-it[2] / TILE); if (!byTile.has(k)) byTile.set(k, []); byTile.get(k).push(it); }
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), S = new THREE.Vector3(), P = new THREE.Vector3();
  const near = [];
  for (const [k, list] of byTile) {
    const grp = new THREE.Group();
    const tm = new THREE.InstancedMesh(trunk, barkMat, list.length), cm = new THREE.InstancedMesh(canopy, needleMat, list.length);
    list.forEach((it, j) => { q.setFromAxisAngle(up, it[4]); S.set(it[3] * 0.42 * it[5], it[3], it[3] * 0.42 * it[5]); P.set(it[0], it[1], it[2]); M.compose(P, q, S); cm.setMatrixAt(j, M); S.set(it[3] * 0.1 + 0.5, it[3] * 0.9, it[3] * 0.1 + 0.5); M.compose(P, q, S); tm.setMatrixAt(j, M); });
    tm.castShadow = cm.castShadow = true; tm.receiveShadow = cm.receiveShadow = true;
    grp.add(tm, cm); const [a, b] = k.split(',').map(Number); grp.userData.c = new THREE.Vector2((a + 0.5) * TILE, -(b + 0.5) * TILE);
    grp.visible = false; scene.add(grp); near.push(grp);
    tm.computeBoundingSphere(); cm.computeBoundingSphere();
  }
  // impostor: render one tree to a texture
  const rt = new THREE.WebGLRenderTarget(256, 512, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  const is = new THREE.Scene(); is.add(new THREE.AmbientLight(0xffffff, 1.3)); const dl = new THREE.DirectionalLight(0xffffff, 1.6); dl.position.set(1, 2, 2); is.add(dl);
  const one = new THREE.Group();
  one.add(new THREE.Mesh(canopy, new THREE.MeshLambertMaterial({ map: T.needles, alphaTest: 0.45, side: THREE.DoubleSide, color: 0xc8d8c0 })));
  const tr = new THREE.Mesh(trunk, new THREE.MeshLambertMaterial({ map: T.bark })); tr.scale.set(0.24, 0.9, 0.24); one.add(tr);
  one.scale.set(0.42, 1, 0.42); is.add(one);
  const oc = new THREE.OrthographicCamera(-0.5, 0.5, 1.0, 0, 0.1, 10); oc.position.set(0, 0, 3);
  billboardJob = () => { const prevT = renderer.toneMapping; renderer.toneMapping = THREE.NoToneMapping; renderer.setRenderTarget(rt); renderer.setClearColor(0x000000, 0); renderer.clear(); renderer.render(is, oc); renderer.setRenderTarget(null); renderer.toneMapping = prevT; };
  const bbGeo = new THREE.PlaneGeometry(1, 1).translate(0, 0.5, 0);
  const bbMat = patch(new THREE.MeshStandardMaterial({ map: rt.texture, alphaTest: 0.4, roughness: 0.9, side: THREE.DoubleSide }), (sh) => { fadeVS(sh); treeShader(sh, true); });
  const bb = new THREE.InstancedMesh(bbGeo, bbMat, items.length);
  items.forEach((it, j) => { S.set(it[3] * 0.84 * it[5], it[3], 1); P.set(it[0], it[1], it[2]); M.compose(P, q.identity(), S); bb.setMatrixAt(j, M); });
  bb.frustumCulled = false; scene.add(bb);
  return { near, count: items.length };
}
let billboardJob = null;
function treeShader(sh, billboard) {
  sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform float nearD; varying float vFadeT;')
    .replace('#include <project_vertex>', billboard ? `
      vec3 ctr = instanceMatrix[3].xyz; float sx = length(instanceMatrix[0].xyz), sy = length(instanceMatrix[1].xyz);
      vec3 toC = cameraPosition - ctr; float dC = length(toC.xz);
      vec3 right = normalize(vec3(toC.z, 0., -toC.x));
      vec3 wp = ctr + right * position.x * sx + vec3(0., position.y * sy, 0.);
      vFadeT = smoothstep(nearD - 30., nearD, dC);
      if (dC < nearD - 30.) wp = ctr;
      vec4 mvPosition = viewMatrix * vec4(wp, 1.0);
      gl_Position = projectionMatrix * mvPosition;` : `
      vec3 ctr = instanceMatrix[3].xyz; float dC = length(cameraPosition.xz - ctr.xz);
      vFadeT = 1.0 - smoothstep(nearD - 30., nearD, dC);
      vec4 mvPosition = vec4( transformed, 1.0 );
      mvPosition = instanceMatrix * mvPosition;
      // gentle sway
      mvPosition.x += sin(mvPosition.y*0.3 + ctr.x) * 0.02 * position.y;
      if (dC > nearD) mvPosition.xyz = ctr;
      mvPosition = modelViewMatrix * mvPosition;
      gl_Position = projectionMatrix * mvPosition;`);
  if (billboard) sh.vertexShader = sh.vertexShader.replace('#include <defaultnormal_vertex>', '#include <defaultnormal_vertex>\n transformedNormal = normalize(normalMatrix * vec3(0.,0.6,0.8));');
  sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n normal = normalize(vNormal); if (dot(normal, normalize(vViewPosition)) > 0.3) normal = -normal;').replace('#include <common>', '#include <common>\nvarying float vFadeT;')
    .replace('#include <alphatest_fragment>', `#include <alphatest_fragment>
      float dth = fract(sin(dot(floor(gl_FragCoord.xy), vec2(12.9898,78.233)))*43758.5453);
      if (vFadeT < dth) discard;`);
}

// grass clumps around the car, re-scattered as it moves
let grass = null;
function buildGrass() {
  const c = document.createElement('canvas'); c.width = 256; c.height = 256; const x = c.getContext('2d'); const r = W.mulberry(3);
  for (let i = 0; i < 70; i++) {
    const x0 = 10 + r() * 236, h = 120 + r() * 130, bend = (r() - 0.5) * 60, dry = r() < 0.4;
    x.strokeStyle = dry ? `rgb(${150 + r() * 40},${135 + r() * 30},${80 + r() * 20})` : `rgb(${60 + r() * 30},${95 + r() * 40},${40 + r() * 20})`;
    x.lineWidth = 1.2 + r() * 1.4; x.beginPath(); x.moveTo(x0, 256); x.quadraticCurveTo(x0 + bend * 0.3, 256 - h * 0.6, x0 + bend, 256 - h); x.stroke();
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  const g1 = new THREE.PlaneGeometry(1, 0.6).translate(0, 0.3, 0), g2 = g1.clone().rotateY(Math.PI / 2), g3 = g1.clone().rotateY(Math.PI / 4);
  const geo = mergeGeos([g1, g2, g3]);
  const mat = patch(new THREE.MeshStandardMaterial({ map: t, alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.9, color: 0xd8d8c8 }), (sh) => {
    sh.vertexShader = sh.vertexShader.replace('#include <defaultnormal_vertex>', '#include <defaultnormal_vertex>\n transformedNormal = normalize(normalMatrix * vec3(0.,1.,0.));');
    sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n normal = normalize(vNormal);');
  });
  const n = QS.grass; const im = new THREE.InstancedMesh(geo, mat, n); im.frustumCulled = false; im.receiveShadow = true; scene.add(im);
  grass = { im, n, slots: new Float32Array(n * 2).fill(1e9), next: 0, rng: W.mulberry(8) };
}
const _M = new THREE.Matrix4(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3();
function updateGrass(cx, cz, idx) {
  if (!grass) return; const R = 70; let changed = false;
  for (let k = 0; k < 260; k++) {
    const j = grass.next; grass.next = (grass.next + 1) % grass.n;
    const dx = grass.slots[j * 2] - cx, dz = grass.slots[j * 2 + 1] - cz;
    if (dx * dx + dz * dz < R * R) continue;
    // new spot near the road, ahead-biased
    const r = grass.rng; let ok = false, px, pz, h;
    for (let t = 0; t < 4 && !ok; t++) {
      const ii = Math.min(N - 1, Math.max(0, idx + Math.floor((r() - 0.25) * R * 1.6))), side = r() < 0.5 ? 1 : -1, u = 5.4 + r() * 22;
      px = RX[ii] + TZ[ii] * side * u + (r() - 0.5) * 3; pz = RZ[ii] - TX[ii] * side * u + (r() - 0.5) * 3;
      h = groundH(px, pz); const map = W.forestCover(px, -pz, h, W.roadDist(grids, px, -pz));
      ok = h > 4 && Math.abs(h - RY[ii]) < 6 && road.seg[ii] !== 2 && map < 0.6;
    }
    grass.slots[j * 2] = ok ? px : 1e9; grass.slots[j * 2 + 1] = ok ? pz : 1e9;
    const sc = ok ? 0.45 + r() * 0.6 : 0;
    _q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), r() * 6.28); _p.set(px, (h ?? 0) - 0.05, pz); _s.set(sc * 1.2, sc, sc * 1.2);
    _M.compose(_p, _q, _s); grass.im.setMatrixAt(j, _M); changed = true;
  }
  if (changed) grass.im.instanceMatrix.needsUpdate = true;
}


// ---------------------------------------------------------------- rocks (shore boulders, cut faces, scattered stones)
function rockGeo(seed) {
  const g = new THREE.IcosahedronGeometry(1, 3), p = g.attributes.position, r = W.mulberry(seed);
  const f = [r() * 3, r() * 3, r() * 3], sx = 0.8 + r() * 0.6, sy = 0.45 + r() * 0.35, sz = 0.8 + r() * 0.5;
  for (let i = 0; i < p.count; i++) {
    let x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const n = 1 + 0.22 * Math.sin(x * 2.1 + f[0]) * Math.cos(y * 2.7 + f[1]) + 0.12 * Math.sin(z * 4.3 + f[2] + x * 3.1) + 0.05 * Math.sin(x * 9 + y * 7 + z * 8);
    x *= n * sx; y *= n * sy; z *= n * sz; if (y < -0.2) y = -0.2 + (y + 0.2) * 0.3;
    p.setXYZ(i, x, y, z);
  }
  g.computeVertexNormals(); return g;
}
function buildRocks() {
  const rng = W.mulberry(77), items = [[], [], []];
  for (let y = W.EXT.y0; y < W.EXT.y1; y += 9) for (let x = W.EXT.x0; x < W.EXT.x1; x += 9) {
    const px = x + (rng() - 0.5) * 8, py = y + (rng() - 0.5) * 8, d = W.roadDist(grids, px, py), rr = rng();
    if (d > 420 || d < 8) continue;
    const dc = W.coastDist(px, py); let p = 0.004, big = 1;
    if (dc > -10 && dc < 30) { p = 0.45; big = 2.2; }
    const h = W.ground(grids, px, py);
    const gx = W.ground(grids, px + 2, py) - h, gy = W.ground(grids, px, py + 2) - h, sl = Math.hypot(gx, gy) / 2;
    if (sl > 0.55 && d < 60) { p = 0.3; big = 1.4; }
    if (W.townMask(px, py) > 0.3) p = 0;
    if (rr > p) continue;
    const sc = (0.4 + rng() ** 2 * 2.2) * big;
    items[Math.floor(rng() * 3)].push([px, h - sc * 0.15, -py, sc, rng() * 6.28, rng() * 0.5]);
  }
  const mat = patch(new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.85 }), (sh) => {
    Object.assign(sh.uniforms, { tRock: { value: T.rock }, tRockN: { value: T.rockN } });
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vRW; varying vec3 vRN;')
      .replace('#include <fog_vertex>', '#include <fog_vertex>\n vec4 rw = modelMatrix * instanceMatrix * vec4(transformed,1.); vRW = rw.xyz; vRN = normalize(mat3(modelMatrix) * mat3(instanceMatrix) * objectNormal);');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
      uniform sampler2D tRock; varying vec3 vRW; varying vec3 vRN;`)
      .replace('#include <map_fragment>', `vec3 bl = pow(abs(vRN), vec3(4.)); bl /= bl.x+bl.y+bl.z;
      vec3 rc = texture2D(tRock, vRW.zy/3.).rgb*bl.x + texture2D(tRock, vRW.xz/3.).rgb*bl.y + texture2D(tRock, vRW.xy/3.).rgb*bl.z;
      rc *= mix(0.75, 1.0, smoothstep(-0.2, 0.6, vRN.y));
      diffuseColor.rgb *= rc;`);
  });
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), P3 = new THREE.Vector3(), S3 = new THREE.Vector3();
  let n = 0;
  items.forEach((list, k) => {
    if (!list.length) return;
    const im = new THREE.InstancedMesh(rockGeo(k * 31 + 5), mat, list.length);
    list.forEach((it, j) => { e.set(it[5] * 0.4, it[4], it[5] * 0.3); q.setFromEuler(e); P3.set(it[0], it[1], it[2]); S3.setScalar(it[3]); M.compose(P3, q, S3); im.setMatrixAt(j, M); });
    im.castShadow = im.receiveShadow = true; im.computeBoundingSphere(); scene.add(im); n += list.length;
  });
  return n;
}

// ---------------------------------------------------------------- tyre smoke
const smoke = [];
function buildSmoke() {
  const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d');
  const g = x.createRadialGradient(64, 64, 4, 64, 64, 62); g.addColorStop(0, 'rgba(235,232,226,0.55)'); g.addColorStop(0.6, 'rgba(225,222,215,0.18)'); g.addColorStop(1, 'rgba(220,220,215,0)');
  x.fillStyle = g; x.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  for (let i = 0; i < 70; i++) { const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, opacity: 0, fog: true })); sp.visible = false; sp.userData = { life: 0, v: new THREE.Vector3() }; scene.add(sp); smoke.push(sp); }
}
let smokeNext = 0, smokeAcc = 0;
function updateSmoke(dt) {
  if (!smoke.length) return;
  const amt = Math.max(0, V.slip - 0.25); smokeAcc += amt * dt * 40;
  const sy = Math.sin(V.yaw), cy = Math.cos(V.yaw);
  while (smokeAcc > 1) {
    smokeAcc -= 1; const sp = smoke[smokeNext]; smokeNext = (smokeNext + 1) % smoke.length;
    const side = Math.random() < 0.5 ? 0.8 : -0.8, back = -1.5;
    sp.position.set(V.x + sy * back + cy * side, V.y + 0.35, V.z + cy * back - sy * side);
    sp.userData.life = 1; sp.userData.v.set((Math.random() - 0.5) * 1.5, 0.6 + Math.random() * 0.6, (Math.random() - 0.5) * 1.5); sp.visible = true;
  }
  for (const sp of smoke) {
    const u = sp.userData; if (u.life <= 0) continue;
    u.life -= dt * 0.45; if (u.life <= 0) { sp.visible = false; continue; }
    sp.position.addScaledVector(u.v, dt); u.v.multiplyScalar(1 - dt * 0.8);
    const s2 = 1 + (1 - u.life) * 5; sp.scale.set(s2, s2, 1); sp.material.opacity = Math.min(1, u.life * 1.4) * 0.6;
  }
}


// ---------------------------------------------------------------- skid marks: rubber laid on the road where the tyres slide
const SKID_MAX = 6000;
const skid = { geo: null, n: 0, last: [null, null, null, null] };
function buildSkids() {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(SKID_MAX * 6 * 3), 3).setUsage(THREE.DynamicDrawUsage));
  g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(SKID_MAX * 6 * 4), 4).setUsage(THREE.DynamicDrawUsage));
  g.setDrawRange(0, 0);
  const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4, fog: true }));
  m.frustumCulled = false; m.renderOrder = 1; scene.add(m); skid.geo = g;
}
function updateSkids() {
  if (!skid.geo) return;
  const sy = Math.sin(V.yaw), cy = Math.cos(V.yaw), slip = V.slip ?? 0;
  // rear tyres mark first; fronts join when the car slides hard
  const wheels = [[-1.5, 0.8, 0.25], [-1.5, -0.8, 0.25], [1.15, 0.78, 0.9], [1.15, -0.78, 0.9]];
  const P = skid.geo.attributes.position.array, C = skid.geo.attributes.color.array;
  for (let w = 0; w < 4; w++) {
    const [back, side, thr] = wheels[w];
    const x = V.x + sy * back + cy * side, z = V.z + cy * back - sy * side, y = groundH(x, z) + 0.02;
    const a = Math.min(0.75, (slip - thr) * 0.9);
    if (a <= 0.02) { skid.last[w] = null; continue; }
    const L0 = skid.last[w]; skid.last[w] = [x, y, z, a];
    if (!L0 || Math.hypot(x - L0[0], z - L0[2]) < 0.25) { if (L0) skid.last[w] = L0; continue; }
    const dx = x - L0[0], dz = z - L0[2], d = Math.hypot(dx, dz) || 1, hw = 0.13, nx = -dz / d * hw, nz = dx / d * hw;
    const k = (skid.n % SKID_MAX), o = k * 18, c = k * 24;
    const quad = [[L0[0] + nx, L0[1], L0[2] + nz, L0[3]], [L0[0] - nx, L0[1], L0[2] - nz, L0[3]], [x + nx, y, z + nz, a],
                  [L0[0] - nx, L0[1], L0[2] - nz, L0[3]], [x - nx, y, z - nz, a], [x + nx, y, z + nz, a]];
    for (let v = 0; v < 6; v++) { P.set(quad[v].slice(0, 3), o + v * 3); C.set([0.025, 0.022, 0.02, quad[v][3]], c + v * 4); }
    skid.n++;
    skid.geo.attributes.position.needsUpdate = true; skid.geo.attributes.color.needsUpdate = true;
    skid.geo.setDrawRange(0, Math.min(skid.n, SKID_MAX) * 6);
  }
}
function clearSkids() { if (skid.geo) { skid.n = 0; skid.last = [null, null, null, null]; skid.geo.setDrawRange(0, 0); } }

// ---------------------------------------------------------------- wet road: water thrown up by the tyres, and light rain
const spray = []; let sprayNext = 0, sprayAcc = 0;
const RAIN = Q.has('rain') ? Math.max(0, Math.min(1, +Q.get('rain'))) : 0.45;
let rain = null;
function buildSpray() {
  const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d');
  const g = x.createRadialGradient(32, 32, 2, 32, 32, 31); g.addColorStop(0, 'rgba(225,230,236,0.65)'); g.addColorStop(0.5, 'rgba(215,222,230,0.22)'); g.addColorStop(1, 'rgba(210,218,226,0)');
  x.fillStyle = g; x.fillRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  for (let i = 0; i < 160; i++) {
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, opacity: 0, fog: true }));
    sp.visible = false; sp.userData = { life: 0, max: 1, v: new THREE.Vector3() }; scene.add(sp); spray.push(sp);
  }
  if (RAIN > 0) buildRain();
}
function updateSpray(dt) {
  if (!spray.length) return;
  const wet = REFL.wet.value, sp = Math.hypot(V.vx, V.vy), sy = Math.sin(V.yaw), cy = Math.cos(V.yaw);
  sprayAcc += Math.max(0, sp - 7) * wet * dt * 3.6;
  while (sprayAcc > 1) {
    sprayAcc -= 1; const s = spray[sprayNext]; sprayNext = (sprayNext + 1) % spray.length;
    const side = Math.random() < 0.5 ? 0.82 : -0.82, back = -1.75 - Math.random() * 0.3;
    s.position.set(V.x + sy * back + cy * side, V.y + 0.18, V.z + cy * back - sy * side);
    const keep = 0.72 + Math.random() * 0.12;                       // the spray keeps some of the car's speed, so it trails behind
    s.userData.v.set(sy * V.vx * keep + cy * side * (0.8 + Math.random()), 1.2 + Math.random() * 2.2, cy * V.vx * keep - sy * side * (0.8 + Math.random()));
    s.userData.max = s.userData.life = 0.45 + Math.random() * 0.4; s.visible = true;
  }
  for (const s of spray) {
    const u = s.userData; if (u.life <= 0) continue;
    u.life -= dt; if (u.life <= 0) { s.visible = false; continue; }
    u.v.y -= 9.81 * dt * 0.5; s.position.addScaledVector(u.v, dt); u.v.multiplyScalar(1 - dt * 1.6);
    const k = 1 - u.life / u.max, sc = 0.45 + k * 2.3; s.scale.set(sc * 1.6, sc, 1);
    const dc = s.position.distanceTo(camera.position);                // no screen-filling puffs right at the lens
    s.material.opacity = Math.sin(Math.PI * Math.min(1, k * 1.2)) * 0.34 * Math.min(1, sp / 25) * THREE.MathUtils.smoothstep(dc, 2.5, 6);
  }
  if (rain) { rain.material.uniforms.time.value += dt; rain.material.uniforms.cam.value.copy(camera.position);
    rain.material.uniforms.vel.value.set(sy * V.vx, 0, cy * V.vx); }
}
// rain: streaks in a box that travels with the camera, drawn in one call; their slant follows the car's speed
function buildRain() {
  const n = Math.round(2600 * RAIN), a = new Float32Array(n * 2 * 4);
  for (let i = 0; i < n; i++) { const x = Math.random(), y = Math.random(), z = Math.random(), r = Math.random();
    a.set([x, y, z, 0], i * 8); a.set([x, y, z, 1], i * 8 + 4); }
  const g = new THREE.BufferGeometry(); g.setAttribute('seed', new THREE.BufferAttribute(a, 4));
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 2 * 3), 3));
  const m = new THREE.ShaderMaterial({
    uniforms: { time: { value: 0 }, cam: { value: new THREE.Vector3() }, vel: { value: new THREE.Vector3() }, tint: { value: new THREE.Color(0xd8dde4) } },
    vertexShader: `attribute vec4 seed; uniform float time; uniform vec3 cam, vel; varying float vA;
      void main() {
        vec3 box = vec3(36.0, 22.0, 36.0), fall = vec3(0.0, -11.0, 0.0);
        vec3 p = seed.xyz * box + fall * time * (0.85 + seed.x * 0.3);
        p = mod(p - cam + box * 0.5, box) - box * 0.5 + cam;              // wrap the box around the camera
        vec3 rel = fall - vel;                                               // the drop as the moving car sees it
        p += rel * 0.04 * seed.w;
        vA = (1.0 - smoothstep(5.0, 17.0, length(p - cam))) * smoothstep(1.2, 2.5, length(p - cam)) * 0.6;
        gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
      }`,
    fragmentShader: `uniform vec3 tint; varying float vA; void main() { gl_FragColor = vec4(tint, vA * 0.95); }`,
    transparent: true, depthWrite: false });
  rain = new THREE.LineSegments(g, m); rain.frustumCulled = false; rain.renderOrder = 2; scene.add(rain);
}
// ---------------------------------------------------------------- car
const car = { root: new THREE.Group(), body: new THREE.Group(), wheels: [], steerPivots: [], brake: null, head: null };
car.root.add(car.body); scene.add(car.root);
async function buildCar() {
  const data = await (await fetch('car.json')).json();
  const dec = (b64, T) => { const s = atob(b64), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return new T(u.buffer); };
  const mats = {
    paint: new THREE.MeshPhysicalMaterial({ color: 0x8c0f16, metalness: 0.55, roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.03 }),
    glass: new THREE.MeshPhysicalMaterial({ color: 0x05080b, metalness: 0.2, roughness: 0.02, clearcoat: 1, transparent: true, opacity: 0.88 }),
    trim: new THREE.MeshStandardMaterial({ color: 0x0b0c0e, metalness: 0.3, roughness: 0.42 }),
    tyre: new THREE.MeshStandardMaterial({ color: 0x141414, roughness: 0.88 }),
    rim: new THREE.MeshStandardMaterial({ color: 0x9a9da3, metalness: 1, roughness: 0.26 }),
    disc: new THREE.MeshStandardMaterial({ color: 0x585858, metalness: 0.9, roughness: 0.45 }),
    caliper: new THREE.MeshStandardMaterial({ color: 0xd8a11a, roughness: 0.4 }),
    exhaust: new THREE.MeshStandardMaterial({ color: 0x777777, metalness: 1, roughness: 0.3 }),
    headlight: new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xfff4e0, emissiveIntensity: 18 }),
    taillight: new THREE.MeshStandardMaterial({ color: 0x400000, emissive: 0xff1010, emissiveIntensity: 6 }),
  };
  car.tail = mats.taillight; car.paint = mats.paint;
  const XM = 2.275;
  const wheelParts = { tyre_f: 1, rim_f: 1, disc_f: 1, caliper_f: 1 };
  const wheelGroups = [0, 1, 2, 3].map(() => ({}));
  for (const [name, d] of Object.entries(data)) {
    const v = dec(d.v, Float32Array), f = dec(d.f, Uint32Array);
    const p = new Float32Array(v.length); for (let i = 0; i < v.length; i += 3) { p[i] = v[i + 1]; p[i + 1] = v[i + 2]; p[i + 2] = v[i] - XM; }
    const base = name.replace(/_f$|_flat$/, ''); const mat = mats[base] ?? mats.trim;
    if (wheelParts[name]) {
      // split per wheel: 0 RL, 1 RR, 2 FL, 3 FR
      const per = [[], [], [], []];
      for (let t = 0; t < f.length; t += 3) { const a = f[t] * 3; const w = (p[a + 2] > 0 ? 2 : 0) + (p[a] > 0 ? 0 : 1); per[w].push(f[t], f[t + 2], f[t + 1]); }
      per.forEach((ix, w) => { if (ix.length) wheelGroups[w][base] = { p, ix, mat }; });
      continue;
    }
    const ix = new Uint32Array(f.length); for (let t = 0; t < f.length; t += 3) { ix[t] = f[t]; ix[t + 1] = f[t + 2]; ix[t + 2] = f[t + 1]; }
    let g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setIndex(new THREE.BufferAttribute(ix, 1));
    if (name.endsWith('_f') || name.endsWith('_flat')) g = g.toNonIndexed();
    g.computeVertexNormals();
    const m = new THREE.Mesh(g, mat); m.castShadow = true; m.receiveShadow = true; car.body.add(m);
  }
  for (let w = 0; w < 4; w++) {
    const parts = wheelGroups[w]; const tp = parts.tyre; if (!tp) continue;
    const bb = new THREE.Box3(); const tmp = new THREE.Vector3();
    for (const i of tp.ix) bb.expandByPoint(tmp.fromArray(tp.p, i * 3));
    const c = bb.getCenter(new THREE.Vector3());
    const pivot = new THREE.Group(); pivot.position.copy(c); car.root.add(pivot);
    const spin = new THREE.Group(); pivot.add(spin);
    for (const [nm, { p, ix, mat }] of Object.entries(parts)) {
      let g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setIndex(ix); g = g.toNonIndexed(); g.translate(-c.x, -c.y, -c.z); g.computeVertexNormals();
      const m = new THREE.Mesh(g, mat); m.castShadow = true; (nm === 'caliper' ? pivot : spin).add(m);
    }
    car.wheels.push({ pivot, spin, front: w >= 2, r: (bb.max.y - bb.min.y) / 2 });
  }
  // soft contact shadow
  const sc = document.createElement('canvas'); sc.width = sc.height = 128; const x = sc.getContext('2d');
  const gr = x.createRadialGradient(64, 64, 10, 64, 64, 64); gr.addColorStop(0, 'rgba(0,0,0,0.75)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = gr; x.fillRect(0, 0, 128, 128);
  const blob = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 5.6).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false }));
  blob.position.y = 0.03; car.root.add(blob);
}


// ---------------------------------------------------------------- traffic: our coupe in other colours, both lanes, lights on
const traffic = [];
function buildTraffic() {
  const cols = [0x1b1d22, 0xd9d9d4, 0x2a3f5a, 0x5b5f63, 0x0e3326, 0x8a8f96, 0x3d1418, 0xc9b79a];
  const n = MOBILE ? 6 : 10;
  for (let k = 0; k < n; k++) {
    const g = new THREE.Group();
    const paint = new THREE.MeshPhysicalMaterial({ color: cols[k % cols.length], metalness: 0.5, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.04 });
    car.body.traverse(o => { if (o.isMesh) { const m = new THREE.Mesh(o.geometry, o.material === car.paint ? paint : o.material); m.castShadow = k < 4; g.add(m); } });
    for (const w of car.wheels) { const p = w.pivot.clone(true); g.add(p); }
    g.userData = { dir: k % 2 ? -1 : 1, s: 0, v: 0 };
    scene.add(g); traffic.push(g);
  }
  resetTraffic(true);
}
function spawn(t, init) {
  const u = t.userData, base = V.s;
  if (u.dir > 0) { u.s = base + (init ? 250 + Math.random() * 1400 : 700 + Math.random() * 900); u.v = 16 + Math.random() * 8; }
  else { u.s = base + (init ? 300 + Math.random() * 1600 : 900 + Math.random() * 900); u.v = 18 + Math.random() * 9; }
  u.s = Math.min(u.s, FINISH_S - 40); u.lane = u.dir > 0 ? -1.8 : 1.8;
}
function resetTraffic(init) { for (const t of traffic) spawn(t, init); }
function updateTraffic(dt) {
  for (const t of traffic) {
    const u = t.userData;
    // keep a gap to whatever is ahead in the same lane, including the player
    let vt = u.v;
    for (const o of traffic) if (o !== t && o.userData.dir === u.dir) { const gap = (o.userData.s - u.s) * u.dir; if (gap > 0 && gap < 40) vt = Math.min(vt, o.userData.vNow ?? vt); }
    const pg = (V.s - u.s) * u.dir, pLane = roadFrame(V.x, V.z, V.idx).u;
    if (pg > 0 && pg < 35 && Math.abs(pLane - u.lane) < 2.2) vt = Math.min(vt, Math.max(0, (V.speed ?? 0) * (u.dir > 0 ? 1 : 0)));
    u.vNow = (u.vNow ?? u.v) + (vt - (u.vNow ?? u.v)) * Math.min(1, dt * 1.5);
    u.s += u.vNow * u.dir * dt;
    if (u.s < V.s - 400 || u.s > V.s + 2600 || u.s < 5 || u.s > FINISH_S - 20) spawn(t, false);
    const i = Math.max(0, Math.min(N - 2, Math.floor(u.s))), f = u.s - i, lx = TZ[i], lz = -TX[i];
    t.position.set(RX[i] + (RX[i + 1] - RX[i]) * f + lx * u.lane, RY[i] + (RY[i + 1] - RY[i]) * f, RZ[i] + (RZ[i + 1] - RZ[i]) * f + lz * u.lane);
    t.rotation.set(0, Math.atan2(TX[i], TZ[i]) + (u.dir < 0 ? Math.PI : 0), 0);
    t.visible = Math.abs(u.s - V.s) < 1800;
    // contact with the player
    const dx = V.x - t.position.x, dz = V.z - t.position.z, d2 = dx * dx + dz * dz;
    if (d2 < 2.2 * 2.2 * 2.6 && Math.abs(V.y - t.position.y) < 2) {
      const d = Math.sqrt(d2) || 1, nx = dx / d, nz = dz / d, push = 2.4 * 1.6 - d;
      V.x += nx * push * 0.5; V.z += nz * push * 0.5;
      const sy = Math.sin(V.yaw), cy = Math.cos(V.yaw), wx = sy * V.vx + cy * V.vy, wz = cy * V.vx - sy * V.vy;
      const tvx = Math.sin(t.rotation.y) * u.vNow, tvz = Math.cos(t.rotation.y) * u.vNow;
      const rel = (wx - tvx) * nx + (wz - tvz) * nz;
      if (rel < 0) { const nwx = wx - nx * rel * 1.4, nwz = wz - nz * rel * 1.4; V.vx = sy * nwx + cy * nwz; V.vy = cy * nwx - sy * nwz; V.r += (Math.random() - 0.5) * 0.8; V.hit = Math.min(1, -rel / 12); audio.crunch(V.hit); u.vNow *= 0.5; }
    }
  }
}

// ---------------------------------------------------------------- roadside lamps along the whole route (glow and reflect in the wet road)
function buildLamps() {
  const pts = [];
  for (let i = 40; i < N; i += 55) {
    if (road.seg[i] === 2) continue;
    const side = (Math.floor(i / 55) % 2) ? 1 : -1, lx = TZ[i] * side, lz = -TX[i] * side;
    pts.push([RX[i] + lx * 6.6, RY[i] - 0.15, RZ[i] + lz * 6.6, Math.atan2(TX[i], TZ[i]) + (side > 0 ? Math.PI / 2 : -Math.PI / 2)]);
  }
  const steel = patch(new THREE.MeshStandardMaterial({ color: 0x3a3d42, metalness: 0.7, roughness: 0.45 }));
  const glow = new THREE.MeshStandardMaterial({ color: 0x222222, emissive: 0xffb36a, emissiveIntensity: settings.tod === 'sunset' ? 14 : 1 });
  const parts = [[new THREE.CylinderGeometry(0.08, 0.12, 8, 8).translate(0, 4, 0), steel], [new THREE.BoxGeometry(0.09, 0.09, 2.2).translate(0, 8, -1.1), steel], [new THREE.BoxGeometry(0.34, 0.12, 0.7).translate(0, 7.94, -2.0), glow]];
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1), up = new THREE.Vector3(0, 1, 0), P3 = new THREE.Vector3();
  for (const [geo, mat] of parts) {
    const im = new THREE.InstancedMesh(geo, mat, pts.length);
    pts.forEach((p, k) => { q.setFromAxisAngle(up, p[3]); M.compose(P3.set(p[0], p[1], p[2]), q, one); im.setMatrixAt(k, M); });
    im.castShadow = mat === steel; im.computeBoundingSphere(); scene.add(im);
  }
}

// ---------------------------------------------------------------- driving model
const V = {
  x: 0, z: 0, y: 0, yaw: 0, vx: 0, vy: 0, r: 0, steer: 0, idx: 0, s: 0, pitch: 0, roll: 0, bodyPitch: 0, bodyRoll: 0,
  gear: 1, rpm: 900, slip: 0, wheelRot: 0, throttle: 0, brake: 0, hb: 0, hit: 0, top: 0,
};
// four-wheel vehicle: per-tyre loads with weight transfer, combined-slip magic-formula tyres, driven rear axle with
// wheel spin, torque curve and auto gearbox with shift cut, ABS / traction control / stability assist, aero
const P = { m: 1420, Iz: 2250, lf: 1.28, lr: 1.37, tw: 1.62, h: 0.47, g: 9.81, mu: 1.12, kPk: 0.11, aPk: 0.15, C: 1.6, B: 1.52,
  Iw: 2.6, brakeT: 9800, bias: 0.64, CdA: 0.42, down: 0.55, rollRes: 0.013, eff: 0.9 };
const TORQUE = [[800, 300], [2000, 420], [3500, 520], [5000, 570], [6200, 560], [7200, 500], [7800, 420], [8100, 0]];
const torqueAt = rpm => { for (let i = 1; i < TORQUE.length; i++) if (rpm <= TORQUE[i][0]) { const [r0, t0] = TORQUE[i - 1], [r1, t1] = TORQUE[i]; return t0 + (t1 - t0) * (rpm - r0) / (r1 - r0); } return 0; };
const WHEELS = [[1.28, 0.81], [1.28, -0.81], [-1.37, 0.81], [-1.37, -0.81]];   // FL FR RL RR (x fwd, y left)
const settingsAssist = { abs: true, tcs: true, esp: true };
const GEARS = [0, 3.3, 2.3, 1.75, 1.38, 1.12, 0.92], FINAL = 3.6, WR = 0.345;
function findIdx(x, z, from, win) {
  let best = from, bd = 1e18;
  const a = Math.max(0, from - win), b = Math.min(N - 1, from + win);
  for (let i = a; i <= b; i++) { const dx = RX[i] - x, dz = RZ[i] - z, d = dx * dx + dz * dz; if (d < bd) { bd = d; best = i; } }
  return best;
}
function roadFrame(x, z, i) {
  const lx = TZ[i], lz = -TX[i];
  const u = (x - RX[i]) * lx + (z - RZ[i]) * lz, a = (x - RX[i]) * TX[i] + (z - RZ[i]) * TZ[i];
  const j = Math.min(N - 1, Math.max(0, i + Math.sign(a))); const t = Math.min(1, Math.abs(a));
  let h = RY[i] + (RY[j] - RY[i]) * t;
  const au = Math.abs(u); if (au > 4.0) h -= Math.min(0.12, (au - 4) * 0.08);
  return { u, h, lx, lz };
}
function placeAt(s) {
  const i = Math.max(0, Math.min(N - 1, Math.round(s)));
  V.x = RX[i] + TZ[i] * -1.8; V.z = RZ[i] - TX[i] * -1.8; V.idx = i; V.s = i; V.yaw = Math.atan2(TX[i], TZ[i]);
  V.vx = V.vy = V.r = V.steer = 0; V.y = RY[i]; V.w = 0; V.gear = 1; V.axF = V.ayF = 0;
}
const input = { up: 0, down: 0, left: 0, right: 0, hb: 0 };
let race = { state: 'menu', t: 0, count: 0, auto: false, finishT: 0 };
function autopilot() {
  const sp = Math.hypot(V.vx, V.vy), look = Math.min(N - 1, V.idx + Math.round(10 + sp * 0.9));
  // traffic: overtake slower cars when the other lane is clear, otherwise follow
  let follow = 99, blocked = false, oncoming = false;
  for (const t of traffic) { const u = t.userData, gap = u.s - V.s;
    if (u.dir > 0 && gap > -8 && gap < 90) { blocked = true; if (gap > 0) follow = Math.min(follow, u.vNow + gap * 0.25); }
    if (u.dir < 0 && gap > -10 && gap < 350) oncoming = true; }
  let k2 = 0; for (let i = V.idx; i < Math.min(N - 1, V.idx + 250); i += 5) k2 = Math.max(k2, Math.abs(road.curv[i]));
  V.apLane = V.apLane ?? -1.8;
  const wantLane = blocked && !oncoming && k2 < 0.012 ? 1.8 : (blocked && V.apLane > 0 && !oncoming ? 1.8 : -1.8);
  V.apLane += THREE.MathUtils.clamp(wantLane - V.apLane, -0.05, 0.05);
  const tx = RX[look] + TZ[look] * V.apLane, tz = RZ[look] - TX[look] * V.apLane;
  const want = Math.atan2(tx - V.x, tz - V.z); let d = want - V.yaw; d = Math.atan2(Math.sin(d), Math.cos(d));
  let vmax = 60;
  for (let i = V.idx; i < Math.min(N - 1, V.idx + 260); i += 3) {
    const vc = Math.sqrt(P.mu * wetGrip() * 0.78 * P.g / Math.max(Math.abs(road.curv[i]), 1e-4));
    vmax = Math.min(vmax, Math.sqrt(vc * vc + 2 * 6.5 * (i - V.idx)));
  }
  if (Math.abs(d) > 0.5) vmax = Math.min(vmax, 8);
  if (V.apLane < 0) vmax = Math.min(vmax, follow);
  return { steer: THREE.MathUtils.clamp(d * 3.2 - V.r * 0.3, -1, 1), th: sp < vmax ? 1 : 0, br: sp > vmax + 2 ? Math.min(1, (sp - vmax) / 6) : 0 };
}
// water on the road takes grip away: soaked asphalt about 18% less, a little more when the car is fast (thin water film)
function wetGrip() { const w = REFL.wet.value, sp = Math.hypot(V.vx, V.vy); return 1 - w * (0.16 + 0.04 * Math.min(1, sp / 60)); }
function magic(x) { return Math.sin(P.C * Math.atan(P.B * x)); }
function physics(dt, controls) {
  if (controls.hold) { V.vx = V.vy = V.r = V.w = 0; V.rpm += ((controls.th ? 900 + controls.th * 9000 : 900) - V.rpm) * Math.min(1, dt * 6); return; }
  const sp = Math.hypot(V.vx, V.vy);
  // steering: speed-sensitive lock, plus a little automatic counter-steer when the rear steps out
  const beta = sp > 3 ? Math.atan2(V.vy, Math.abs(V.vx)) : 0;
  const lock = 0.58 / (1 + sp / 32);
  const target = controls.steer * lock + (settingsAssist.esp ? THREE.MathUtils.clamp(beta * 0.55, -0.25, 0.25) : 0);
  V.steer += THREE.MathUtils.clamp(target - V.steer, -dt * 4.5, dt * 4.5);
  const cy = Math.cos(V.yaw), sy = Math.sin(V.yaw), d = V.steer, cd = Math.cos(d), sd = Math.sin(d);
  // gearbox
  V.shiftT = Math.max(0, (V.shiftT ?? 0) - dt);
  if (V.gear === -1 && (controls.th > 0 || V.vx > 1)) V.gear = 1;
  if (V.gear >= 1 && controls.br > 0 && controls.th === 0 && V.vx < 0.6 && V.vx > -0.5) V.gear = -1;
  const ratio = V.gear === -1 ? -3.0 : GEARS[V.gear];
  V.w = V.w ?? 0;
  let wheelRpm = Math.abs(V.w * ratio * FINAL) * 60 / (2 * Math.PI);
  if (V.gear >= 1 && V.shiftT === 0) {
    if (wheelRpm > 7350 && V.gear < 6) { V.gear++; V.shiftT = 0.14; }
    else if (V.gear > 1 && wheelRpm * GEARS[V.gear - 1] / GEARS[V.gear] < 6600 && wheelRpm < 3300) { V.gear--; V.shiftT = 0.12; }
  }
  // engine: clutch slips at launch so rpm can't drop below a launch speed under throttle
  const launch = controls.th > 0 ? 2600 + controls.th * 1800 : 900;
  const rpmT = Math.max(wheelRpm, Math.min(launch, 900 + wheelRpm * 3));
  V.rpm += (Math.min(8100, rpmT) - V.rpm) * Math.min(1, dt * 20);
  let Te = V.shiftT > 0 ? 0 : controls.th * torqueAt(V.rpm);
  if (controls.th === 0) Te -= 35 + V.rpm * 0.012;                    // engine braking
  if (V.rpm > 7950) Te = Math.min(Te, 0);                            // limiter
  let Tdrive = Te * ratio * FINAL * P.eff;
  if (controls.th === 0 && Math.abs(V.vx) < 1.5) Tdrive = 0;
  // loads
  const L = P.lf + P.lr, down = P.down * sp * sp;
  const Fs = [P.m * P.g * P.lr / L / 2 + down * 0.23, P.m * P.g * P.lr / L / 2 + down * 0.23, P.m * P.g * P.lf / L / 2 + down * 0.27, P.m * P.g * P.lf / L / 2 + down * 0.27];
  const dLong = P.m * (V.axF ?? 0) * P.h / L / 2, dLat = P.m * (V.ayF ?? 0) * P.h / P.tw;
  const Fz = [Fs[0] - dLong - dLat * 0.55, Fs[1] - dLong + dLat * 0.55, Fs[2] + dLong - dLat * 0.45, Fs[3] + dLong + dLat * 0.45].map(f => Math.max(80, f));
  // brakes (front/rear bias) and handbrake on the rear
  let TbF = controls.br * P.brakeT * P.bias / 2, TbR = controls.br * P.brakeT * (1 - P.bias) / 2 + (controls.hb ? 3500 : 0);
  if (V.gear === -1) { TbF = TbR = 0; Tdrive = controls.br * -torqueAt(2500) * 3.0 * FINAL * P.eff * 0.5; }
  let Fx = 0, Fy = 0, Mz = 0, slipMax = 0, kRear = 0;
  for (let i = 0; i < 4; i++) {
    const [xi, yi] = WHEELS[i], front = i < 2;
    let vxw = V.vx - V.r * yi, vyw = V.vy + V.r * xi;
    if (front) { const a = vxw * cd + vyw * sd, b = -vxw * sd + vyw * cd; vxw = a; vyw = b; }
    const mu = P.mu * wetGrip() * (1.06 - 0.06 * Fz[i] / 3600) * (front ? 1 : 1.07), D = mu * Fz[i];
    const alpha = Math.atan2(vyw, Math.max(Math.abs(vxw), 1.0));
    let fx, fy;
    if (front) {
      // free-rolling front with brakes; ABS holds the tyre near peak
      const want = -Math.sign(vxw) * TbF / WR;
      const cap = D * (settingsAssist.abs ? 0.97 : 1);
      fx = Math.abs(vxw) < 0.2 ? 0 : THREE.MathUtils.clamp(want, -cap, cap);
      const lockF = !settingsAssist.abs && TbF / WR > D;
      const sa = alpha / P.aPk, fyMax = Math.sqrt(Math.max(0, D * D - fx * fx));
      fy = -fyMax * magic(Math.abs(sa)) * Math.sign(sa) * (lockF ? 0.4 : 1);
    } else {
      const kap = (V.w * WR - vxw) / Math.max(Math.abs(vxw), 6);
      kRear += kap / 2;
      const kx = kap / P.kPk, ay = alpha / P.aPk, sc = Math.hypot(kx, ay) || 1e-6, F = D * magic(sc);
      fx = F * kx / sc; fy = -F * ay / sc;
      slipMax = Math.max(slipMax, sc);
    }
    slipMax = Math.max(slipMax, Math.abs(alpha / P.aPk) * (front ? 0.8 : 1));
    V.wfx = V.wfx || []; V.wfx[i] = fx;
    if (front) { const bx = fx * cd - fy * sd, by = fx * sd + fy * cd; fx = bx; fy = by; }
    Fx += fx; Fy += fy; Mz += xi * fy - yi * fx;
  }
  // rear axle spin: drive torque vs tyre reaction and brakes; traction control trims torque on wheelspin
  if (settingsAssist.tcs && kRear > 0.07 && Tdrive > 0) Tdrive *= Math.max(0.1, 1 - (kRear - 0.07) * 14);
  if (settingsAssist.abs && kRear < -0.12) TbR *= 0.3;
  const reaction = (V.wfx[2] + V.wfx[3]) * WR;
  V.w += (Tdrive - reaction) / P.Iw * dt;
  const wb = 2 * TbR / P.Iw * dt; if (Math.abs(V.w) <= wb) V.w = controls.hb && Math.abs(V.vx) > 1 ? 0 : V.w * 0.5; else V.w -= Math.sign(V.w) * wb;
  // body
  const vabs = Math.hypot(V.vx, V.vy);
  Fx -= P.CdA * V.vx * vabs + P.rollRes * P.m * P.g * Math.tanh(V.vx * 2);
  Fy -= P.CdA * V.vy * vabs * 2;
  Fx -= P.m * P.g * Math.sin(V.pitch);
  let ax = Fx / P.m, ay = Fy / P.m;
  V.vx += (ax + V.r * V.vy) * dt; V.vy += (ay - V.r * V.vx) * dt; V.r += Mz / P.Iz * dt;
  // stability assist
  if (settingsAssist.esp && sp > 5) {
    const lim = controls.hb ? 0.7 : 0.16;
    if (Math.abs(beta) > lim) { const ex = Math.abs(beta) - lim; V.r += Math.sign(V.vy) * Math.sign(V.vx) * ex * 30 * dt; V.r *= 1 - Math.min(0.5, ex * 4 * dt); }
    if (!controls.hb && Math.abs(controls.steer) < 0.05) V.r *= 1 - Math.min(1, dt * 1.5);
  }
  // parked: settle cleanly
  if (sp < 0.6 && controls.th === 0 && V.gear !== -1) { V.vx *= 1 - Math.min(1, dt * 6); V.vy *= 1 - Math.min(1, dt * 6); V.r *= 1 - Math.min(1, dt * 6); V.w = V.vx / WR; }
  if (sp < 3) { const k = 1 - sp / 3; V.vy *= 1 - k * Math.min(1, dt * 8); V.r += (V.vx * Math.tan(V.steer) / L - V.r) * k * Math.min(1, dt * 8); }
  // filtered accelerations drive weight transfer and body motion
  V.axF = (V.axF ?? 0) + (ax - (V.axF ?? 0)) * Math.min(1, dt * 12);
  V.ayF = (V.ayF ?? 0) + (ay - (V.ayF ?? 0)) * Math.min(1, dt * 12);
  V.ax = V.axF; V.ay = V.ayF;
  V.yaw += V.r * dt;
  const wx = sy * V.vx + cy * V.vy, wz = cy * V.vx - sy * V.vy;
  V.x += wx * dt; V.z += wz * dt;
  V.slip = Math.max(0, slipMax - 0.7) * THREE.MathUtils.smoothstep(sp, 2, 8) + Math.max(0, Math.abs(kRear) - 0.12) * 2;
  V.wheelRotR = (V.wheelRotR ?? 0) + V.w * dt;
  // stay on the road: the shoulders end in a soft barrier
  V.idx = findIdx(V.x, V.z, V.idx, 30);
  const fr = roadFrame(V.x, V.z, V.idx), lim = 4.6;
  if (Math.abs(fr.u) > lim && !V.noWall) {
    const pen = Math.abs(fr.u) - lim, sg = Math.sign(fr.u);
    V.x -= fr.lx * sg * pen; V.z -= fr.lz * sg * pen;
    const vn = wx * fr.lx * sg + wz * fr.lz * sg;
    if (vn > 0) {
      let nwx = wx - fr.lx * sg * vn * 1.3, nwz = wz - fr.lz * sg * vn * 1.3;
      const scrub = 1 - Math.min(0.5, vn * 0.04); nwx *= scrub; nwz *= scrub;
      V.vx = sy * nwx + cy * nwz; V.vy = cy * nwx - sy * nwz; V.r *= 0.6;
      if (vn > 2) { V.hit = Math.min(1, vn / 15); audio.crunch(V.hit); }
      // turn the car toward the road direction
      const roadYaw = Math.atan2(TX[V.idx], TZ[V.idx]); let d = roadYaw - V.yaw; d = Math.atan2(Math.sin(d), Math.cos(d));
      V.yaw += d * (Math.abs(d) < 1.4 ? 0.15 : 0.05);
    }
  }
  V.s = V.idx;
  // height and pitch from the road under the axles
  const f1 = roadFrame(V.x + sy * 1.3, V.z + cy * 1.3, findIdx(V.x + sy * 1.3, V.z + cy * 1.3, V.idx, 6));
  const f2 = roadFrame(V.x - sy * 1.37, V.z - cy * 1.37, findIdx(V.x - sy * 1.37, V.z - cy * 1.37, V.idx, 6));
  V.y = (f1.h * 1.37 + f2.h * 1.3) / 2.67; V.pitch = Math.atan2(f1.h - f2.h, 2.67);
  V.wheelRot += V.vx / WR * dt;
  V.speed = sp;
  V.top = Math.max(V.top, sp);
}

// ---------------------------------------------------------------- audio
const audio = (() => {
  let ctx = null, eng = null, sq = null, wind = null, filt = null, gain = null, squeal = null, master = null;
  function noiseBuf(c) { const b = c.createBuffer(1, c.sampleRate * 2, c.sampleRate), d = b.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; return b; }
  return {
    start() {
      if (ctx) { ctx.resume?.(); return; }
      try { ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch { return; }
      master = ctx.createGain(); master.gain.value = 0.55; master.connect(ctx.destination);
      filt = ctx.createBiquadFilter(); filt.type = 'lowpass'; filt.frequency.value = 900; filt.Q.value = 2;
      gain = ctx.createGain(); gain.gain.value = 0.0; filt.connect(gain); gain.connect(master);
      eng = ctx.createOscillator(); eng.type = 'sawtooth'; sq = ctx.createOscillator(); sq.type = 'square';
      const g2 = ctx.createGain(); g2.gain.value = 0.35; sq.connect(g2); g2.connect(filt); eng.connect(filt); eng.start(); sq.start();
      const nb = noiseBuf(ctx);
      wind = ctx.createBufferSource(); wind.buffer = nb; wind.loop = true; const wf = ctx.createBiquadFilter(); wf.type = 'lowpass'; wf.frequency.value = 500;
      this.wg = ctx.createGain(); this.wg.gain.value = 0; wind.connect(wf); wf.connect(this.wg); this.wg.connect(master); wind.start();
      squeal = ctx.createBufferSource(); squeal.buffer = nb; squeal.loop = true; const sf = ctx.createBiquadFilter(); sf.type = 'bandpass'; sf.frequency.value = 1800; sf.Q.value = 8;
      this.sg = ctx.createGain(); this.sg.gain.value = 0; squeal.connect(sf); sf.connect(this.sg); this.sg.connect(master); squeal.start();
      this.nb = nb;
    },
    update(rpm, th, speed, slip) {
      if (!ctx) return; const t = ctx.currentTime, f = rpm / 60 * 3; // 6 cylinders: 3 pulses per rev
      eng.frequency.setTargetAtTime(f, t, 0.03); sq.frequency.setTargetAtTime(f * 0.5, t, 0.03);
      filt.frequency.setTargetAtTime(400 + rpm * 0.25 + th * 900, t, 0.05);
      gain.gain.setTargetAtTime(0.06 + th * 0.12, t, 0.05);
      this.wg.gain.setTargetAtTime(Math.min(0.5, (speed / 70) ** 2 * 0.5), t, 0.1);
      this.sg.gain.setTargetAtTime(Math.min(0.16, Math.max(0, slip - 0.09) * 1.2), t, 0.05);
    },
    beep(hi) { if (!ctx) return; const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.value = hi ? 1320 : 660; g.gain.value = 0.2; g.gain.setTargetAtTime(0, ctx.currentTime + (hi ? 0.5 : 0.2), 0.05); o.connect(g); g.connect(master); o.start(); o.stop(ctx.currentTime + 1); },
    crunch(k) { if (!ctx || !this.nb) return; const s = ctx.createBufferSource(); s.buffer = this.nb; const f = ctx.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 700; const g = ctx.createGain(); g.gain.value = 0.4 * k; g.gain.setTargetAtTime(0, ctx.currentTime + 0.05, 0.08); s.connect(f); f.connect(g); g.connect(master); s.start(); s.stop(ctx.currentTime + 0.5); },
    mute(m) { if (master) master.gain.value = m ? 0 : 0.55; },
  };
})();

// ---------------------------------------------------------------- post
let composer = null, bloom = null;
const gradePass = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, time: { value: 0 }, vig: { value: 0.32 }, speed: { value: 0 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float time, vig, speed; varying vec2 vUv;
  void main(){ vec2 c = vUv - 0.5;
    vec3 col = texture2D(tDiffuse, vUv).rgb;
    float r = dot(c, c);
    float bl = speed * smoothstep(0.02, 0.25, r);
    if (bl > 0.001) { vec3 acc = col; for (int i = 1; i < 6; i++) acc += texture2D(tDiffuse, vUv - c * bl * float(i) * 0.012).rgb; col = acc / 6.0; }
    // tiny chromatic fringe at the edges
    col.r = mix(col.r, texture2D(tDiffuse, vUv - c*0.004).r, 0.7); col.b = mix(col.b, texture2D(tDiffuse, vUv + c*0.004).b, 0.7);
    float lum = dot(col, vec3(0.299,0.587,0.114));
    col = mix(vec3(lum), col, 1.14);
    col += mix(vec3(-0.012, 0.004, 0.02), vec3(0.03, 0.008, -0.025), smoothstep(0.1, 0.7, lum));
    col = smoothstep(vec3(-0.02), vec3(1.02), col);
    col *= 1.0 - vig * smoothstep(0.08, 0.6, r);
    float n = fract(sin(dot(vUv*vec2(1920.,1080.) + time, vec2(12.9898,78.233)))*43758.5453);
    col += (n - 0.5) * 0.018;
    gl_FragColor = vec4(col, 1.0); }`,
});
function buildComposer() {
  composer = new EffectComposer(renderer); composer.setPixelRatio(QS.pr); composer.setSize(innerWidth, innerHeight);
  composer.addPass(new RenderPass(scene, camera));
  if (QS.bloom) { bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.28, 0.5, 3.0); composer.addPass(bloom); }
  composer.addPass(new OutputPass());
  if (QS.grade) composer.addPass(gradePass);
}

// ---------------------------------------------------------------- camera
const cam = { mode: 0, pos: new THREE.Vector3(), look: new THREE.Vector3(), shake: 0, orbit: 0 };
const CAM_MODES = ['Chase', 'Far chase', 'Bonnet'];
function updateCamera(dt) {
  const sp = Math.hypot(V.vx, V.vy), sy = Math.sin(V.yaw), cy = Math.cos(V.yaw);
  const carP = new THREE.Vector3(V.x, V.y, V.z);
  if (race.state === 'finish' || race.state === 'menu') {
    cam.orbit += dt * (race.state === 'menu' ? 0.07 : 0.12);
    const a = Math.atan2(sunDir.x, sunDir.z) + 0.9 * Math.sin(cam.orbit * 1.3) + (race.state === 'menu' ? 0 : cam.orbit), rr = race.state === 'menu' ? 9.5 : 9.5;
    const want = new THREE.Vector3(V.x + Math.sin(a) * rr, V.y + 1.6 + 0.6 * Math.sin(cam.orbit * 0.7), V.z + Math.cos(a) * rr);
    want.y = Math.max(want.y, groundH(want.x, want.z) + 0.6);
    cam.pos.lerp(want, Math.min(1, dt * 2)); cam.look.lerp(carP.clone().add(new THREE.Vector3(0, 0.7, 0)), Math.min(1, dt * 4));
    camera.position.copy(cam.pos); camera.lookAt(cam.look); camera.fov = 45; camera.updateProjectionMatrix(); return;
  }
  // velocity-led heading for the chase cam
  const wx = sy * V.vx + cy * V.vy, wz = cy * V.vx - sy * V.vy;
  let hd = V.yaw; if (sp > 4) { const vh = Math.atan2(wx, wz); let d = vh - V.yaw; d = Math.atan2(Math.sin(d), Math.cos(d)); hd = V.yaw + d * 0.35; }
  if (cam.mode === 2) {
    const p = carP.clone().add(new THREE.Vector3(sy * 0.35, 1.12, cy * 0.35));
    camera.position.copy(p); camera.lookAt(p.x + sy * 10, p.y - 0.35 + Math.sin(V.pitch) * 10, p.z + cy * 10);
    camera.fov = 68 + sp * 0.1;
  } else {
    const back = cam.mode === 0 ? 6.2 : 9.5, upH = cam.mode === 0 ? 1.9 : 2.9;
    cam.hd = cam.hd ?? hd; let dh = hd - cam.hd; dh = Math.atan2(Math.sin(dh), Math.cos(dh)); cam.hd += dh * (1 - Math.exp(-dt * 5));
    const want = new THREE.Vector3(V.x - Math.sin(cam.hd) * back, V.y + upH, V.z - Math.cos(cam.hd) * back);
    cam.pos.x = want.x; cam.pos.z = want.z; cam.pos.y += (want.y - cam.pos.y) * (1 - Math.exp(-dt * 6));
    if (Math.abs(cam.pos.y - want.y) > 10) cam.pos.y = want.y;
    cam.pos.y = Math.max(cam.pos.y, groundH(cam.pos.x, cam.pos.z) + 0.8, V.y + 0.9);
    const look = new THREE.Vector3(V.x + Math.sin(hd) * 3.5, V.y + 1.0, V.z + Math.cos(hd) * 3.5);
    cam.look.lerp(look, 1 - Math.exp(-dt * 12)); if (cam.look.distanceTo(look) > 20) cam.look.copy(look);
    camera.position.copy(cam.pos);
    cam.shake = Math.max(cam.shake * Math.exp(-dt * 6), V.hit); V.hit = 0;
    const sh = cam.shake * 0.12 + Math.min(1, sp / 70) * 0.012;
    camera.position.x += (Math.random() - 0.5) * sh; camera.position.y += (Math.random() - 0.5) * sh;
    camera.lookAt(cam.look);
    camera.fov = 58 + sp * 0.16;
  }
  camera.updateProjectionMatrix();
}

// ---------------------------------------------------------------- UI and input
function setLoad(t, f) { const e = $('loadtxt'); if (e) e.textContent = t; const b = $('loadbar'); if (b) b.style.width = Math.round(f * 100) + '%'; }
const keys = {};
addEventListener('keydown', e => {
  keys[e.code] = 1;
  if (e.code === 'KeyC') cycleCam();
  if (e.code === 'KeyR' && race.state === 'race') { placeAt(V.idx); }
  if (e.code === 'KeyM') audio.mute(!(audio.m = !audio.m));
  if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space'].includes(e.code)) e.preventDefault();
});
addEventListener('keyup', e => { keys[e.code] = 0; });
function cycleCam() { cam.mode = (cam.mode + 1) % 3; $('cambtn').textContent = CAM_MODES[cam.mode]; }
$('cambtn').addEventListener('click', cycleCam);
for (const [id, k] of [['tl', 'left'], ['tr', 'right'], ['tg', 'up'], ['tb', 'down']]) {
  const el = $(id);
  const on = e => { e.preventDefault(); input[k] = 1; el.classList.add('on'); }, off = e => { e.preventDefault(); input[k] = 0; el.classList.remove('on'); };
  el.addEventListener('pointerdown', on); el.addEventListener('pointerup', off); el.addEventListener('pointercancel', off); el.addEventListener('pointerleave', off);
}
function readControls(dt) {
  let steer = 0, th = 0, br = 0, hb = 0;
  const L = keys.ArrowLeft || keys.KeyA || input.left, R = keys.ArrowRight || keys.KeyD || input.right;
  steer = (L ? 1 : 0) - (R ? 1 : 0);
  th = keys.ArrowUp || keys.KeyW || input.up ? 1 : 0; br = keys.ArrowDown || keys.KeyS || input.down ? 1 : 0; hb = keys.Space ? 1 : 0;
  const gp = navigator.getGamepads?.()[0];
  if (gp) { if (Math.abs(gp.axes[0]) > 0.08) steer = -gp.axes[0]; th = Math.max(th, gp.buttons[7]?.value ?? 0); br = Math.max(br, gp.buttons[6]?.value ?? 0); hb = hb || gp.buttons[0]?.pressed ? 1 : 0; }
  // smooth digital steering
  V.steerIn = V.steerIn ?? 0; const rate = steer === 0 ? 5 : 3.2;
  V.steerIn += THREE.MathUtils.clamp(steer - V.steerIn, -rate * dt, rate * dt);
  return { steer: V.steerIn, th, br, hb };
}
const fmt = t => { const m = Math.floor(t / 60), s = t - m * 60; return m + ':' + (s < 10 ? '0' : '') + s.toFixed(1); };
let lastSeg = -1;
function hud() {
  const sp = Math.hypot(V.vx, V.vy) * 3.6;
  $('spd').textContent = Math.round(sp); $('gear').textContent = V.gear === -1 ? 'R' : V.gear;
  $('rpm').style.width = Math.min(100, V.rpm / 78) + '%';
  $('time').textContent = fmt(race.t);
  const done = Math.max(0, Math.min(1, (V.s - START_S) / (FINISH_S - START_S)));
  $('prog').style.width = (done * 100) + '%';
  $('left').textContent = ((FINISH_S - V.s) / 1000).toFixed(1) + ' km to go';
  const sg = road.seg[V.idx];
  if (sg !== lastSeg) { lastSeg = sg; toast(W.SEG_NAME[W.SEG[sg]]); $('segname').textContent = W.SEG_NAME[W.SEG[sg]]; }
}
let toastT = null;
function toast(t) { const e = $('toast'); e.textContent = t; e.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(() => e.classList.remove('on'), 2400); }
function segMarks() {
  const b = $('segs'); b.innerHTML = W.SEG.filter(k => road.segRange[k][1] > START_S && road.segRange[k][0] < FINISH_S).map(k => { const [a, c] = road.segRange[k]; return `<span style="left:${Math.max(0, (a - START_S) / (FINISH_S - START_S) * 100)}%">${W.SEG_NAME[k]}</span>`; }).join('');
}

function startRace(auto) {
  audio.start();
  race = { state: 'count', t: 0, count: 3.999, auto, finishT: 0 }; clearSkids();
  placeAt(START_S - 22); V.top = 0; V.gear = 1;
  cam.pos.set(V.x - Math.sin(V.yaw) * 6.2, V.y + 1.9, V.z - Math.cos(V.yaw) * 6.2); cam.look.set(V.x, V.y + 1, V.z); cam.hd = V.yaw;
  $('menu').classList.add('off'); $('finish').classList.add('off'); $('hud').classList.remove('off');
  $('touch').classList.toggle('off', !MOBILE || auto);
  lastSeg = -1; lastBeep = 4; resetTraffic(true);
}
let lastBeep = 4;
function finish() {
  race.state = 'finish'; race.finishT = race.t; cam.orbit = 0;
  $('ftime').textContent = fmt(race.t);
  $('fstats').textContent = `Average ${(((FINISH_S - START_S) / race.t) * 3.6).toFixed(0)} km/h · Top ${(V.top * 3.6).toFixed(0)} km/h · ${((FINISH_S - START_S) / 1000).toFixed(1)} km`;
  let best = null; try { best = +localStorage.getItem('saltline-best') || null; if (!race.auto && (!best || race.t < best)) { localStorage.setItem('saltline-best', race.t); best = race.t; } } catch { }
  $('fbest').textContent = best ? 'Best ' + fmt(best) : '';
  setTimeout(() => $('finish').classList.remove('off'), 1500);
}

// ---------------------------------------------------------------- boot
let trees = null; window.dbg = { V, cam, camera, car, race: () => race, renderer, trees: () => trees, physics: (...a) => physics(...a), placeAt: s => placeAt(s), assist: settingsAssist };
async function boot() {
  const qk = Q.get('q'); if (qk && QUAL[qk]) { settings.quality = qk; QS = QUAL[qk]; renderer.setPixelRatio(QS.pr); }
  const tk = Q.get('tod'); if (tk && TOD[tk]) settings.tod = tk;
  await tick('Shaping the coast', 0.15); await loadSkyHDR(); applyTOD(settings.tod);
  sun.shadow.mapSize.set(QS.shadow, QS.shadow); const sc = sun.shadow.camera; sc.left = -70; sc.right = 70; sc.top = 70; sc.bottom = -70; sc.near = 1; sc.far = 900; sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.04;
  await tick('Building the land', 0.25); buildCoarse();
  await tick('Paving the road', 0.45); buildRoadMesh(); buildRoadside();
  await tick('Building the harbour town', 0.55); buildTown();
  await tick('Planting the forest', 0.65); trees = buildTrees(); treeU.nearD.value = QS.near3d;
  await tick('Placing rocks', 0.75); buildRocks();
  await tick('Preparing the car', 0.8); await buildCar(); buildGrass(); buildSmoke(); buildSkids(); buildSpray(); buildTraffic(); buildLamps();
  buildComposer(); initReflection();
  placeAt(START_S - 22); cam.pos.set(V.x + 6, V.y + 2, V.z + 6); cam.look.set(V.x, V.y + 0.7, V.z);
  await tick('Detailing the terrain', 0.9); updateFine(V.x, -V.z, true);
  if (billboardJob) billboardJob();
  segMarks();
  document.querySelectorAll('[data-tod]').forEach(b => { b.classList.toggle('sel', b.dataset.tod === settings.tod); b.onclick = () => { applyTOD(b.dataset.tod); document.querySelectorAll('[data-tod]').forEach(x => x.classList.toggle('sel', x === b)); }; });
  document.querySelectorAll('[data-q]').forEach(b => { b.classList.toggle('sel', b.dataset.q === settings.quality); b.onclick = () => { settings.quality = b.dataset.q; location.search = '?q=' + b.dataset.q + '&tod=' + settings.tod; }; });
  $('go').onclick = () => startRace(false); $('watch').onclick = () => startRace(true); $('again').onclick = () => startRace(race.auto); $('menubtn').onclick = () => { race.state = 'menu'; $('finish').classList.add('off'); $('hud').classList.add('off'); $('menu').classList.remove('off'); $('touch').classList.add('off'); };
  $('loading').classList.add('off'); $('menu').classList.remove('off');
  if (Q.has('s')) { placeAt(+Q.get('s')); race.state = 'race'; race.auto = true; $('menu').classList.add('off'); $('hud').classList.remove('off'); cam.pos.set(V.x - Math.sin(V.yaw) * 6, V.y + 2, V.z - Math.cos(V.yaw) * 6); if (Q.has('v')) { V.vx = +Q.get('v'); } }
  if (Q.has('cam')) cam.mode = +Q.get('cam');
  if (Q.has('sim')) {
    placeAt(START_S); let t = 0, hits = 0, maxU = 0, stuck = 0, vmax = 0; const dt = 1 / 1000;
    const oc = audio.crunch; audio.crunch = () => hits++;
    while (V.s < FINISH_S && t < 1500) { const ap = autopilot(); physics(dt, { steer: ap.steer, th: ap.th, br: ap.br, hb: 0 }); t += dt;
      { let d = Math.atan2(TX[V.idx], TZ[V.idx]) - V.yaw; d = Math.atan2(Math.sin(d), Math.cos(d)); const sp = Math.hypot(V.vx, V.vy); V.st = (sp < 2.5 || Math.abs(d) > 2.2) ? (V.st ?? 0) + dt : 0; if (V.st > 1.5) { placeAt(V.idx + 5); V.st = 0; console.log('RESET', V.s); } }
      const fr = roadFrame(V.x, V.z, V.idx); maxU = Math.max(maxU, Math.abs(fr.u)); vmax = Math.max(vmax, V.vx); if (V.vx < 1 && t > 5) { stuck++; if (stuck % 2000 === 1) console.log('STUCK', V.s, V.vx.toFixed(2), V.vy.toFixed(2), V.r.toFixed(2), fr.u.toFixed(2), ap.th, ap.br, ap.steer.toFixed(2)); } }
    audio.crunch = oc; console.log('SIM', JSON.stringify({ t: t.toFixed(1), s: V.s, hits, maxU: maxU.toFixed(2), vmax: (vmax * 3.6).toFixed(0), stuck }));
  }
  last = performance.now(); requestAnimationFrame(frame);
}
function tick(t, f) { setLoad(t, f); return new Promise(r => setTimeout(r, 30)); }

let last = 0, acc = 0, fpsT = 0, frames = 0, gTimer = 0;
function frame(now) {
  requestAnimationFrame(frame);
  let dt = Math.min(0.05, (now - last) / 1000); last = now;
  if (Q.has('fixed')) dt = 1 / 30;
  // race state
  let controls = { steer: 0, th: 0, br: 0, hb: 0 };
  if (race.state === 'count') {
    race.count -= dt; const c = Math.ceil(race.count);
    if (c !== lastBeep && c >= 1 && c <= 3) { lastBeep = c; audio.beep(false); }
    $('count').textContent = c >= 1 ? c : 'GO'; $('count').classList.add('on');
    controls.th = Math.max(readControls(dt).th * 0.6, 0) ; controls.hold = 1;
    if (race.count <= 0) { race.state = 'race'; audio.beep(true); setTimeout(() => $('count').classList.remove('on'), 700); }
  } else if (race.state === 'race') {
    race.t += dt;
    const c = readControls(dt); const ap = autopilot();
    controls = race.auto ? { steer: ap.steer, th: ap.th, br: ap.br, hb: 0 } : c;
    if (V.s >= FINISH_S) finish();
    // back on track automatically if stuck or facing the wrong way
    { let d = Math.atan2(TX[V.idx], TZ[V.idx]) - V.yaw; d = Math.atan2(Math.sin(d), Math.cos(d));
      const sp = Math.hypot(V.vx, V.vy);
      race.stuck = (sp < 2.5 || Math.abs(d) > 2.2) ? (race.stuck ?? 0) + dt : 0;
      if (race.stuck > (race.auto ? 1.5 : 3.5)) { placeAt(V.idx + 5); race.stuck = 0; toast('Back on track'); } }
  } else if (race.state === 'finish') { controls.br = 0.6; }
  const sub = Math.ceil(dt / 0.001); if (race.state !== 'menu') for (let i = 0; i < sub; i++) physics(dt / sub, controls);
  // place car
  car.root.position.set(V.x, V.y, V.z);
  car.root.rotation.set(0, 0, 0); car.root.rotateY(V.yaw); car.root.rotateX(-V.pitch);
  // suspension: spring-damper body pitch/roll/heave driven by g-forces, plus fine road texture at speed
  if (!Number.isFinite(V.bodyRoll + V.bodyPitch + (V.rv ?? 0) + (V.pv ?? 0))) { V.bodyRoll = V.bodyPitch = V.rv = V.pv = 0; }
  { const sdt = Math.min(dt, 0.033), tr = THREE.MathUtils.clamp((V.ay ?? 0) * 0.0065, -0.06, 0.06), tp = THREE.MathUtils.clamp((Number.isFinite(V.ax) ? V.ax : 0) * 0.0045, -0.045, 0.045);
    V.rv = (V.rv ?? 0) + ((tr - V.bodyRoll) * 140 - V.rv * 15) * sdt; V.bodyRoll += V.rv * sdt;
    V.pv = (V.pv ?? 0) + ((tp - V.bodyPitch) * 160 - V.pv * 16) * sdt; V.bodyPitch += V.pv * sdt;
    const spd = V.speed || 0, ss = V.s || 0;
    const bump = (Math.sin(ss * 2.1) * 0.6 + Math.sin(ss * 5.3 + 1) * 0.3 + Math.sin(ss * 0.37) * 1.2) * 0.0035 * Math.min(1, spd / 25);
    car.body.rotation.set(-V.bodyPitch + bump * 0.6, 0, V.bodyRoll + bump * 0.4); car.body.position.y = bump - Math.abs(V.bodyPitch) * 0.2; }
  for (const w of car.wheels) { w.spin.rotation.x = w.front ? V.wheelRot : (V.wheelRotR ?? V.wheelRot); if (w.front) w.pivot.rotation.y = V.steer; }
  if (car.tail) car.tail.emissiveIntensity = controls.br > 0 ? 22 : 6;
  // world streaming
  updateFine(V.x, -V.z, false); updateSmoke(dt); updateSkids(); updateSpray(dt); if (race.state !== 'menu') updateTraffic(dt);
  gTimer += dt; if (gTimer > 0.05) { gTimer = 0; updateGrass(V.x, V.z, V.idx); }
  if (trees) for (const g of trees.near) { const dx = g.userData.c.x - V.x, dz = g.userData.c.y - V.z; g.visible = dx * dx + dz * dz < (QS.near3d + 200) ** 2; }
  sun.position.set(V.x + sunDir.x * 400, V.y + sunDir.y * 400, V.z + sunDir.z * 400); sun.target.position.set(V.x, V.y, V.z);
  sky.position.copy(camera.position);
  seaTime.value = now / 1000; cloudMat.uniforms.time.value = now / 1000; gradePass.uniforms.time.value = now % 1000; gradePass.uniforms.speed.value = THREE.MathUtils.smoothstep(V.speed ?? 0, 30, 70) * (cam.mode === 2 ? 0.6 : 1) * (race.state === 'race' ? 1 : 0);
  audio.update(V.rpm, controls.th, Math.hypot(V.vx, V.vy), V.slip);
  updateCamera(dt);
  // fog sun direction in view space
  FOG.fogSunDir.value.copy(sunDir).transformDirection(camera.matrixWorldInverse);
  if (race.state !== 'menu') hud();
  renderReflection();
  composer ? composer.render() : renderer.render(scene, camera);
  frames++; fpsT += dt; if (fpsT > 1) { $('fps').textContent = Math.round(frames / fpsT) + ' fps'; frames = 0; fpsT = 0; }
}
addEventListener('resize', () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); composer?.setSize(innerWidth, innerHeight); });
boot().catch(e => { console.error(e); setLoad('Something went wrong: ' + e.message, 1); });

