// The skies behind the Gold Cloths: five procedural Saint Seiya worlds on one lightweight sky
// dome + particle layer (zero textures, 180 fps, all reacting to uTime and uCosmo):
//   - cosmos:    the Milky Way, spiral galaxies, nebulae and 4-pointed twinkling stars
//   - sanctuary: Greek twilight over the 12 Houses, Clock Tower with 12 flames and level temples
//   - asgard:    arctic midnight with crisp cyan/violet Aurora Borealis ribbons, Polaris and fjords
//   - poseidon:  abyssal underwater temple with layered Doric colonnades, god-rays and sea surface
//   - eclipse:   Hades' Greatest Eclipse — pitch-black sun, molten-gold corona and aligned planets
// The dome is a ShaderMaterial, so the viewer's clipping plane under the plinth does not cut it.
import * as THREE from 'three';
import type { BackgroundId } from '../core/state/viewer-state';

export interface Sky {
  dome: THREE.Mesh<THREE.SphereGeometry, THREE.ShaderMaterial>;
  stars: THREE.Points<THREE.BufferGeometry, THREE.ShaderMaterial>;
  setBackground(id: BackgroundId): void;
  update(t: number, cosmo: number, pixelRatio: number): void;
  dispose(): void;
}

const MODE_INDEX: Record<BackgroundId, number> = {
  cosmos: 0,
  sanctuary: 1,
  asgard: 2,
  poseidon: 3,
  eclipse: 4,
};

const DOME_VERTEX = /* glsl */ `
varying vec3 vWorld;
void main() {
  vec4 w = modelMatrix * vec4(position, 1.0);
  vWorld = w.xyz;
  gl_Position = projectionMatrix * viewMatrix * w;
}`;

const COMMON_GLSL = /* glsl */ `
uniform float uTime;
uniform float uCosmo;
varying vec3 vWorld;

float hash13(vec3 p) {
  p = fract(p * 0.1031);
  p += dot(p, p.zyx + 31.32);
  return fract((p.x + p.y) * p.z);
}
vec3 hash33(vec3 p) {
  p = fract(p * vec3(0.1031, 0.1030, 0.0973));
  p += dot(p, p.yxz + 33.33);
  return fract((p.xxy + p.yxx) * p.zyx);
}
float noise(vec3 x) {
  vec3 i = floor(x);
  vec3 f = fract(x);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(hash13(i), hash13(i + vec3(1, 0, 0)), f.x), mix(hash13(i + vec3(0, 1, 0)), hash13(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(hash13(i + vec3(0, 0, 1)), hash13(i + vec3(1, 0, 1)), f.x), mix(hash13(i + vec3(0, 1, 1)), hash13(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float fbm(vec3 p) {
  float s = 0.0;
  float a = 0.5;
  for (int i = 0; i < OCTAVES; i++) {
    s += a * noise(p);
    p = p * 2.03 + vec3(1.7, 9.2, 3.1);
    a *= 0.5;
  }
  return s;
}
vec3 rotY(vec3 v, float a) {
  float c = cos(a), s = sin(a);
  return vec3(c * v.x + s * v.z, v.y, -s * v.x + c * v.z);
}
// Seam-free signed azimuth difference between two unit XZ directions.
float angDiff(vec2 a, vec2 b) {
  return atan(a.x * b.y - a.y * b.x, dot(a, b));
}
float starLayer(vec3 d, float scale, float density, float radius) {
  vec3 p = d * scale;
  vec3 cell = floor(p);
  float h = hash13(cell);
  if (h > density) return 0.0;
  vec3 o = hash33(cell) * 0.7 + 0.15;
  float dist = length(fract(p) - o);
  float tw = 0.7 + 0.3 * sin(uTime * (0.6 + h * 9.0) + h * 61.0);
  return smoothstep(radius, 0.0, dist) * (0.35 + 0.65 * h / density) * tw;
}
`;

const COSMOS_FRAGMENT = COMMON_GLSL + /* glsl */ `
// A spiral galaxy seen at an angle: centre direction, angular size, position angle, tilt, spin.
vec3 galaxy(vec3 d, vec3 c, float size, float pa, float tilt, float spin, vec3 tint) {
  float ca = dot(d, c);
  if (ca < cos(size * 4.0)) return vec3(0.0);
  vec3 t1 = normalize(cross(c, vec3(0.0, 1.0, 0.0)));
  vec3 t2 = cross(c, t1);
  vec3 q = d - c * ca;
  vec2 p = vec2(dot(q, t1), dot(q, t2)) / size;
  float cp = cos(pa), sp = sin(pa);
  p = vec2(cp * p.x - sp * p.y, sp * p.x + cp * p.y);
  p.y /= tilt;
  float r = length(p);
  float th = atan(p.y, p.x);
  float phase = 2.0 * th - 4.2 * log(r + 0.03) + spin * uTime;
  float arms = pow(0.5 + 0.5 * cos(phase), 3.0);
  float lanes = 1.0 - 0.55 * pow(0.5 + 0.5 * cos(phase + 1.25), 8.0);
  float clump = 0.65 + 0.7 * noise(vec3(p * 9.0, size * 31.0));
  float disc = exp(-r * 2.6) * (0.18 + 0.95 * arms * clump) * lanes;
  float core = exp(-r * r * 28.0);
  return tint * disc * 0.95 + vec3(1.0, 0.86, 0.62) * core * 1.05;
}

void main() {
  vec3 d = normalize(vWorld - cameraPosition);
  // the sky turns with the star field (Points rotated by +t around y)
  vec3 n = rotY(d, -uTime * 0.0035);

  // deep night: a little lighter and bluer toward the horizon
  float horizon = 1.0 - abs(d.y);
  vec3 col = mix(vec3(0.004, 0.007, 0.020), vec3(0.012, 0.020, 0.052), pow(horizon, 3.0));

  // Milky Way: a tilted band of blue and violet clouds with dark dust lanes
  vec3 bandN = normalize(vec3(0.22, 0.93, 0.30));
  float band = exp(-pow(dot(n, bandN) / 0.30, 2.0));
  float cloud = fbm(n * 3.1 + vec3(0.0, uTime * 0.004, 0.0));
  float detail = fbm(n * 8.5 + 4.0);
  float dust = smoothstep(0.42, 0.72, fbm(n * 5.2 + 13.0));
  vec3 blue = vec3(0.10, 0.20, 0.62);
  vec3 violet = vec3(0.42, 0.13, 0.58);
  vec3 teal = vec3(0.05, 0.36, 0.52);
  vec3 gold = vec3(0.75, 0.52, 0.18);
  vec3 milky = mix(blue, violet, smoothstep(0.35, 0.75, detail)) * pow(max(cloud - 0.18, 0.0) * 1.5, 2.6) * 0.95;
  milky += vec3(0.62, 0.56, 0.75) * pow(max(cloud - 0.5, 0.0) * 3.2, 3.0) * 0.45;
  col += band * milky * (1.0 - 0.75 * dust);

  // scattered nebulae away from the band, one warm cloud of cosmo
  float neb = fbm(n * 1.7 + 21.0);
  col += mix(violet, teal, fbm(n * 2.4 + 7.0)) * pow(max(neb - 0.48, 0.0) * 2.8, 2.2) * 0.45;
  col += gold * pow(max(fbm(n * 2.0 + 41.0) - 0.55, 0.0) * 2.6, 2.4) * (0.22 + 0.6 * uCosmo);

#ifdef GALAXIES
  // around the horizon, where the orbiting camera sees the sky behind the cloth
  col += galaxy(n, normalize(vec3(-0.80, -0.04, -0.60)), 0.070, 0.6, 0.42, 0.035, vec3(0.55, 0.65, 1.0));
  col += galaxy(n, normalize(vec3(-0.18, -0.30, -0.94)), 0.042, -0.9, 0.55, -0.05, vec3(0.80, 0.55, 1.0));
  col += galaxy(n, normalize(vec3(0.86, -0.08, 0.50)), 0.075, 2.1, 0.35, 0.04, vec3(0.50, 0.80, 1.0));
  col += galaxy(n, normalize(vec3(-0.92, -0.26, 0.30)), 0.050, 1.2, 0.62, -0.06, vec3(0.95, 0.70, 0.95));
  col += galaxy(n, normalize(vec3(0.62, -0.02, -0.78)), 0.055, -0.3, 0.30, 0.05, vec3(0.60, 0.70, 1.0));
  col += galaxy(n, normalize(vec3(0.05, -0.18, 0.98)), 0.060, 0.9, 0.45, -0.04, vec3(0.70, 0.62, 1.0));
  col += galaxy(n, normalize(vec3(0.40, 0.35, 0.85)), 0.034, -1.4, 0.70, 0.06, vec3(0.55, 0.85, 1.0));
#endif

  // dust of faint stars, denser inside the band
  float stars = starLayer(n, 260.0, 0.10 + 0.22 * band, 0.16) * 0.9
              + starLayer(n, 520.0, 0.06 + 0.20 * band, 0.18) * 0.6
              + starLayer(n, 140.0, 0.05, 0.10) * 1.4;
  col += vec3(0.78, 0.86, 1.0) * stars;

  col *= 1.0 + uCosmo * 0.55;
  gl_FragColor = vec4(col, 1.0);
}`;

// 2. SANTUÁRIO — Deep Greek midnight-twilight over the Twelve Houses, Clock Tower & Doric temples
const SANCTUARY_FRAGMENT = COMMON_GLSL + /* glsl */ `
float ridgeHeight(vec3 ring) {
  return -0.295 + 0.042 * fbm(ring * 3.6 + vec3(11.2, 0.0, 2.8)) + 0.015 * fbm(ring * 9.5 + 1.5);
}

void main() {
  vec3 d = normalize(vWorld - cameraPosition);
  vec2 xz = normalize(d.xz + vec2(1e-5, 0.0));
  vec3 ring = vec3(xz.x, 0.0, xz.y);
  float h0 = -0.265;
  float elev = d.y - h0;

  // Deep Greek night sky above a rich narrow Aegean dusk glow at the horizon
  vec3 zenith = vec3(0.005, 0.010, 0.034);
  vec3 nightIndigo = vec3(0.018, 0.026, 0.088);
  vec3 duskViolet = vec3(0.095, 0.048, 0.135);
  vec3 duskAmber = vec3(0.32, 0.155, 0.065);

  vec3 col = mix(duskAmber, duskViolet, smoothstep(-0.02, 0.095, elev));
  col = mix(col, nightIndigo, smoothstep(0.06, 0.22, elev));
  col = mix(col, zenith, smoothstep(0.18, 0.52, elev));

  // Warm sunset afterglow tucked low along the distant horizon behind the mountains
  vec2 sunAz = normalize(vec2(-0.60, -0.80));
  float sunAlign = max(0.0, dot(xz, sunAz));
  float lowBand = exp(-pow((elev - 0.015) / 0.085, 2.0));
  col += vec3(0.42, 0.21, 0.075) * pow(sunAlign, 3.0) * lowBand * (0.75 + 0.55 * uCosmo);

  // Wispy twilight clouds lit subtly in gold along their lower edges
  if (elev > 0.0 && elev < 0.45) {
    vec3 cp = vec3(xz * 3.0, elev * 9.0) + vec3(uTime * 0.006, 0.0, -uTime * 0.004);
    float c = fbm(cp) * 0.72 + fbm(cp * 2.3 + 5.3) * 0.28;
    float cMask = smoothstep(0.50, 0.80, c) * smoothstep(0.01, 0.07, elev) * (1.0 - smoothstep(0.20, 0.42, elev));
    vec3 cTint = mix(vec3(0.06, 0.04, 0.11), vec3(0.30, 0.15, 0.08), pow(sunAlign, 2.5) * (1.0 - smoothstep(0.0, 0.16, elev)));
    col = mix(col, cTint, cMask * 0.55);
  }

  // Crisp stars glittering across the indigo Greek night sky
  vec3 nStar = rotY(d, -uTime * 0.0025);
  float starFade = smoothstep(0.04, 0.20, elev);
  float st = starLayer(nStar, 260.0, 0.10, 0.15) * 0.9 + starLayer(nStar, 140.0, 0.045, 0.10) * 1.35;
  col += vec3(0.84, 0.90, 1.0) * st * starFade;

  // Seamless 360° distant mountain ranges (two atmospheric depth layers)
  float farH = h0 + 0.020 + 0.048 * fbm(ring * 2.3 + vec3(3.1, 0.0, 7.4)) + 0.015 * sin(xz.x * 5.0 + xz.y * 3.0);
  float midH = h0 - 0.005 + 0.040 * fbm(ring * 3.4 + vec3(8.5, 0.0, 1.9));
  float nearH = ridgeHeight(ring);

  vec3 farCol = mix(vec3(0.028, 0.025, 0.068), vec3(0.095, 0.052, 0.082), pow(sunAlign, 3.0) * 0.5);
  col = mix(col, farCol, smoothstep(farH + 0.002, farH - 0.002, d.y));
  vec3 midCol = mix(vec3(0.018, 0.019, 0.046), vec3(0.055, 0.032, 0.058), pow(sunAlign, 3.0) * 0.4);
  col = mix(col, midCol, smoothstep(midH + 0.002, midH - 0.002, d.y));

  // Landmark 1: Sanctuary Clock Tower (Torre do Relógio) — level stone spire on the right peak
  vec2 clockDir = normalize(vec2(-0.33, -0.944));
  float aClock = angDiff(xz, clockDir);
  float clockGround = ridgeHeight(vec3(clockDir.x, 0.0, clockDir.y)) - 0.018;
  float clockTop = -0.075;
  float towerT = clamp((d.y - clockGround) / max(clockTop - clockGround, 0.01), 0.0, 1.0);
  float towerHalfW = mix(0.0135, 0.0095, towerT);
  float inShaft = smoothstep(towerHalfW + 0.0008, towerHalfW - 0.0006, abs(aClock)) * step(clockGround, d.y) * step(d.y, clockTop);
  // Stepped classical stone cornices + pointed triangular capstone
  float cornice1 = step(abs(aClock), 0.0128) * step(clockTop - 0.004, d.y) * step(d.y, clockTop + 0.002);
  float cornice2 = step(abs(aClock), 0.0124) * step(clockTop - 0.044, d.y) * step(d.y, clockTop - 0.040);
  float spireH = max(0.0, 0.017 * (1.0 - abs(aClock) / 0.0115));
  float inSpire = step(clockTop, d.y) * step(d.y, clockTop + spireH);
  float clockSil = max(max(inShaft, max(cornice1, cornice2)), inSpire);

  // Landmark 2: Classical Sanctuary Temple — LEVEL acropolis terrace on the left mountain!
  vec2 templeDir = normalize(vec2(-0.80, -0.60));
  float aTemple = angDiff(xz, templeDir);
  float tBase = ridgeHeight(vec3(templeDir.x, 0.0, templeDir.y)) + 0.002;
  float tColTop = tBase + 0.036;
  float tHalfW = 0.050;
  // Flat acropolis foundation retaining wall so the temple sits dead-level on the hill
  float acropolis = smoothstep(tHalfW + 0.016, tHalfW + 0.010, abs(aTemple)) * step(tBase - 0.035, d.y) * step(d.y, tBase + 0.004);
  float stylobate = step(abs(aTemple), tHalfW + 0.008) * step(tBase - 0.004, d.y) * step(d.y, tBase + 0.005);
  float entab = step(abs(aTemple), tHalfW + 0.006) * step(tColTop - 0.006, d.y) * step(d.y, tColTop + 0.004);
  float pedH = max(0.0, 0.018 * (1.0 - abs(aTemple) / (tHalfW + 0.007)));
  float pediment = step(tColTop + 0.003, d.y) * step(d.y, tColTop + 0.003 + pedH);
  float colWave = cos((aTemple / tHalfW) * 3.14159 * 5.0);
  float cols = step(abs(aTemple), tHalfW) * step(tBase, d.y) * step(d.y, tColTop) * smoothstep(0.18, 0.45, colWave);
  float templeSil = max(max(acropolis, stylobate), max(max(entab, pediment), cols));

  // Warm temple brazier fire glowing subtly between the Doric columns
  float porticoGlow = exp(-pow(aTemple / 0.036, 2.0)) * exp(-pow((d.y - (tBase + 0.014)) / 0.014, 2.0));
  col += vec3(0.85, 0.48, 0.16) * porticoGlow * (0.45 + 0.55 * uCosmo) * (1.0 - cols);

  // Foreground Sanctuary slope + silhouettes in deep sculpted night stone
  vec3 stoneCol = mix(vec3(0.010, 0.012, 0.028), vec3(0.022, 0.022, 0.048), smoothstep(nearH - 0.08, nearH, d.y));
  float nearMask = max(smoothstep(nearH + 0.0018, nearH - 0.0018, d.y), max(clockSil, templeSil));
  col = mix(col, stoneCol, nearMask);

  // Recessed Zodiac Fire Clock face atop the tower with 12 distinct crisp golden embers!
  vec2 dialP = vec2(aClock, d.y - (clockTop - 0.022));
  float dialR = length(dialP);
  float dialBg = smoothstep(0.0112, 0.0098, dialR);
  col = mix(col, vec3(0.008, 0.012, 0.028), dialBg);
  float dialRing = exp(-abs(dialR - 0.0098) * 900.0);
  float dialAng = atan(dialP.y, dialP.x);
  // 12 discrete flames around the clock perimeter (controlled brightness so bloom stays crisp!)
  float flames = pow(0.5 + 0.5 * cos(dialAng * 12.0), 18.0) * exp(-abs(dialR - 0.0096) * 520.0);
  float flicker = 0.86 + 0.14 * sin(uTime * 4.5 + dialAng * 7.0);
  col += vec3(0.95, 0.66, 0.24) * (dialRing * 0.35 + flames * 0.95 * flicker) * (1.0 + 0.55 * uCosmo);
  col += vec3(0.75, 0.44, 0.14) * exp(-dialR * 68.0) * (0.18 + 0.35 * uCosmo);

  // Distant torchlights dotting the winding stone steps of the Twelve Houses
  float torchBand = smoothstep(nearH - 0.006, nearH - 0.025, d.y) * smoothstep(nearH - 0.11, nearH - 0.04, d.y);
  float torchHash = starLayer(vec3(xz, d.y * 2.4), 56.0, 0.04, 0.13);
  col += vec3(0.92, 0.58, 0.22) * torchHash * torchBand * 0.78;

  if (uCosmo > 0.01) {
    float beam = (exp(-pow(aClock / 0.045, 2.0)) + exp(-pow(aTemple / 0.075, 2.0))) * smoothstep(h0, h0 + 0.35, d.y);
    col += vec3(0.88, 0.62, 0.24) * beam * uCosmo * 0.28;
  }

  gl_FragColor = vec4(col, 1.0);
}`;

// 3. ASGARD — Deep arctic midnight sky, crisp dancing cyan/violet Aurora ribbons, Polaris & fjords
const ASGARD_FRAGMENT = COMMON_GLSL + /* glsl */ `
float fjordNear(vec3 ring) {
  float r1 = 1.0 - abs(fbm(ring * 3.1 + vec3(4.2, 0.0, 9.1)) * 2.0 - 1.0);
  float r2 = 1.0 - abs(fbm(ring * 6.8 + vec3(1.7, 0.0, 5.4)) * 2.0 - 1.0);
  return -0.305 + 0.062 * pow(r2, 1.8) + 0.022 * r1;
}

void main() {
  vec3 d = normalize(vWorld - cameraPosition);
  vec2 xz = normalize(d.xz + vec2(1e-5, 0.0));
  vec3 ring = vec3(xz.x, 0.0, xz.y);
  float h0 = -0.285;
  float elev = d.y - h0;

  // Deep dark arctic midnight sky so the dancing Aurora ribbons and Gold Cloth both pop!
  vec3 zenith = vec3(0.004, 0.009, 0.026);
  vec3 midNight = vec3(0.009, 0.022, 0.056);
  vec3 frostGlow = vec3(0.018, 0.048, 0.095);
  vec3 col = mix(frostGlow, midNight, smoothstep(-0.02, 0.22, elev));
  col = mix(col, zenith, smoothstep(0.16, 0.58, elev));

  // Crisp polar starfield
  vec3 nStar = rotY(d, -uTime * 0.002);
  float st = starLayer(nStar, 250.0, 0.11, 0.14) * 0.95
           + starLayer(nStar, 480.0, 0.065, 0.15) * 0.55
           + starLayer(nStar, 130.0, 0.045, 0.10) * 1.35;
  col += vec3(0.76, 0.90, 1.0) * st * smoothstep(-0.02, 0.10, elev);

  // Distinct, undulating Aurora Borealis ribbons against dark night sky (strictly b >= g!)
  float aurFade = smoothstep(0.01, 0.10, elev) * (1.0 - smoothstep(0.38, 0.72, elev));
  if (aurFade > 0.001) {
    vec3 aurAccum = vec3(0.0);
    for (int i = 0; i < 3; i++) {
      float fi = float(i);
      float sp = 0.055 + fi * 0.02;
      float phase = xz.x * (3.4 + fi * 1.4) + xz.y * (2.6 - fi * 0.8);
      float drift = fbm(vec3(xz * (2.4 + fi * 0.8), fi * 5.1 + uTime * sp));
      float ribbonY = 0.065 + fi * 0.052 + (drift - 0.45) * 0.16 + 0.028 * sin(phase + uTime * (0.14 + fi * 0.05));
      float ly = elev - ribbonY;
      // Crisp glowing lower ribbon edge fading smoothly upward into tall magnetic curtains
      float shape = smoothstep(-0.012, 0.008, ly) * exp(-max(ly, 0.0) * (12.5 - fi * 1.5));
      // Fine vertical shimmering aurora rays
      float rayField = fbm(vec3(xz * (18.0 + fi * 7.0) + vec2(uTime * 0.04, 0.0), elev * 1.2 + fi * 2.9));
      float rays = pow(smoothstep(0.28, 0.84, rayField), 1.35);
      // Horizontal density breakup so distinct ribbons dance instead of uniform fog
      float patchMask = smoothstep(0.28, 0.74, fbm(vec3(xz * 1.8, fi * 7.3 - uTime * 0.03)));
      float intensity = shape * rays * patchMask * (0.58 - fi * 0.11);
      // Icy cyan bottom -> royal sapphire mid -> polar violet top (always b >= g)
      vec3 cBot = vec3(0.14, 0.64, 0.88);
      vec3 cMid = vec3(0.14, 0.36, 0.88);
      vec3 cTop = vec3(0.42, 0.20, 0.82);
      vec3 bandCol = mix(cBot, cMid, smoothstep(0.0, 0.075, ly));
      bandCol = mix(bandCol, cTop, smoothstep(0.06, 0.18, ly));
      aurAccum += bandCol * intensity;
    }
    col += aurAccum * aurFade * (0.85 + 0.55 * uCosmo);
  }

  // Polaris (A Estrela Polar) tucked cleanly below the top-right header with crisp thin diffraction rays
  vec3 polarisDir = normalize(vec3(-0.37, -0.088, -0.925));
  float ca = dot(d, polarisDir);
  if (ca > 0.96) {
    vec3 t1 = normalize(cross(polarisDir, vec3(0.0, 1.0, 0.0)));
    vec3 t2 = cross(polarisDir, t1);
    vec3 q = d - polarisDir * ca;
    vec2 sp = vec2(dot(q, t1), dot(q, t2));
    float r = length(sp);
    float core = exp(-r * r * 14000.0) * 1.15 + exp(-r * 62.0) * 0.32;
    float crossRays = exp(-abs(sp.x) * 680.0) * exp(-abs(sp.y) * 32.0)
                    + exp(-abs(sp.y) * 680.0) * exp(-abs(sp.x) * 32.0);
    float twinkle = 0.90 + 0.10 * sin(uTime * 2.2);
    col += vec3(0.74, 0.90, 1.0) * (core + crossRays * 0.72) * twinkle * (1.0 + 0.55 * uCosmo);
  }

  // Natural layered Nordic fjord mountains (no neon edge line — sculpted moonlight shading instead!)
  float rFar = 1.0 - abs(fbm(ring * 2.9 + vec3(6.4, 0.0, 2.3)) * 2.0 - 1.0);
  float farPeak = h0 + 0.015 + 0.075 * pow(rFar, 1.6);
  float nearPeak = fjordNear(ring);

  // Far misty glacial ridge
  float farMask = smoothstep(farPeak + 0.0022, farPeak - 0.002, d.y);
  vec3 farIce = mix(vec3(0.014, 0.032, 0.068), vec3(0.026, 0.058, 0.112), smoothstep(farPeak - 0.06, farPeak, d.y));
  col = mix(col, farIce, farMask);

  // Distant Valhalla Palace gothic spires sitting LEVEL on a rocky left cliff
  vec2 valDir = normalize(vec2(-0.79, -0.613));
  float aVal = angDiff(xz, valDir);
  float vBase = fjordNear(vec3(valDir.x, 0.0, valDir.y)) - 0.004;
  float spireMain = max(0.0, 0.056 * (1.0 - abs(aVal) / 0.010));
  float spireL = max(0.0, 0.038 * (1.0 - abs(aVal + 0.017) / 0.008));
  float spireR = max(0.0, 0.038 * (1.0 - abs(aVal - 0.017) / 0.008));
  float keep = step(abs(aVal), 0.028) * step(vBase - 0.018, d.y) * step(d.y, vBase + 0.018);
  float valSil = max(keep, step(d.y, vBase + max(spireMain, max(spireL, spireR))) * step(vBase, d.y));

  // Foreground dark alpine peaks with subtle icy moonlight snow slopes
  float nearMask = max(smoothstep(nearPeak + 0.0018, nearPeak - 0.0018, d.y), valSil);
  float slopeSnow = smoothstep(nearPeak - 0.022, nearPeak, d.y) * smoothstep(0.42, 0.72, fbm(ring * 14.0 + vec3(0.0, d.y * 18.0, 0.0)));
  vec3 darkFjord = mix(vec3(0.007, 0.014, 0.032), vec3(0.016, 0.036, 0.072), smoothstep(nearPeak - 0.09, nearPeak, d.y));
  darkFjord += vec3(0.045, 0.095, 0.155) * slopeSnow;
  col = mix(col, darkFjord, nearMask);

  // Subtle tiny warm golden hall pinpoints in Valhalla Palace
  float winBand = step(abs(aVal), 0.020) * step(vBase + 0.005, d.y) * step(d.y, vBase + 0.009);
  float winDots = smoothstep(0.78, 0.96, cos(aVal * 520.0));
  col += vec3(0.92, 0.68, 0.30) * winBand * winDots * 0.55;

  gl_FragColor = vec4(col, 1.0);
}`;

// 4. POSEIDON — Abyssal Underwater Temple with layered Doric colonnades, god-rays & rippling ocean ceiling
const POSEIDON_FRAGMENT = COMMON_GLSL + /* glsl */ `
void main() {
  vec3 d = normalize(vWorld - cameraPosition);
  vec2 xz = normalize(d.xz + vec2(1e-5, 0.0));
  float y = d.y;
  float az = atan(d.x, d.z);

  // Deep dramatic abyssal ocean palette so UI text and Gold Cloth both leap off the sea!
  vec3 abyss = vec3(0.003, 0.011, 0.030);
  vec3 deepSea = vec3(0.008, 0.036, 0.082);
  vec3 midSea = vec3(0.018, 0.082, 0.158);
  vec3 upperSea = vec3(0.048, 0.185, 0.310);

  vec3 col = mix(abyss, deepSea, smoothstep(-0.46, -0.22, y));
  col = mix(col, midSea, smoothstep(-0.22, -0.02, y));
  col = mix(col, upperSea, smoothstep(-0.02, 0.28, y));

  // Shimmering sunlit ocean surface caustics overhead (strictly b > g)
  float surfMask = smoothstep(-0.08, 0.16, y);
  if (surfMask > 0.001) {
    vec2 sp = d.xz / max(y + 0.26, 0.12);
    float w1 = fbm(vec3(sp * 1.6 + vec2(uTime * 0.12, -uTime * 0.08), uTime * 0.08));
    float w2 = fbm(vec3(sp * 3.0 - vec2(uTime * 0.09, uTime * 0.11), 4.2 + uTime * 0.07));
    float caust = pow(clamp(1.0 - abs(w1 - w2) * 3.8, 0.0, 1.0), 3.0);
    col += vec3(0.18, 0.50, 0.72) * caust * surfMask * (0.58 + 0.55 * uCosmo);
  }

  // High-contrast slanted volumetric underwater god-rays descending through the dark sea
  float rayCoord = az * 7.5 + y * 3.4;
  float r1 = pow(0.5 + 0.5 * sin(rayCoord + uTime * 0.20), 6.0);
  float r2 = pow(0.5 + 0.5 * sin(rayCoord * 1.67 - uTime * 0.14 + 1.9), 7.0);
  float r3 = pow(0.5 + 0.5 * sin(rayCoord * 0.58 + uTime * 0.10 + 0.7), 4.0);
  float rNoise = 0.55 + 0.45 * fbm(vec3(xz * 3.5, y * 1.6 + uTime * 0.05));
  float rayFade = smoothstep(-0.40, -0.04, y) * (1.0 - smoothstep(0.14, 0.55, y));
  float rays = (r1 * 0.60 + r2 * 0.55 + r3 * 0.25) * rNoise * rayFade;
  col += vec3(0.10, 0.36, 0.58) * rays * (0.68 + 0.65 * uCosmo);

  // Far misty underwater colonnade (16 slender Doric columns supporting a continuous sunken architrave)
  float farSec = 6.2831853 / 16.0;
  float farA = mod(az + 0.12 + farSec * 0.5, farSec) - farSec * 0.5;
  float farTop = -0.115;
  float farHW = 0.013;
  float farShaft = smoothstep(farHW + 0.002, farHW - 0.001, abs(farA)) * smoothstep(farTop + 0.003, farTop - 0.002, y);
  float farCap = smoothstep(farHW + 0.007, farHW + 0.004, abs(farA)) * step(farTop - 0.008, y) * step(y, farTop + 0.004);
  float farArch = step(farTop + 0.003, y) * step(y, farTop + 0.015);
  float farMask = max(max(farShaft, farCap), farArch);
  col = mix(col, vec3(0.009, 0.036, 0.078), farMask * 0.42);

  // Midground monumental Sea Pillars (12 fluted Doric columns framing both sides of the armor)
  float nearSec = 6.2831853 / 12.0;
  float nearA = mod(az + 0.28 + nearSec * 0.5, nearSec) - nearSec * 0.5;
  float nearIdx = floor(mod(az + 0.28 + nearSec * 0.5, 6.2831853) / nearSec);
  float nearTop = -0.055 + 0.025 * sin(nearIdx * 2.1);
  float nearHW = 0.021;
  float nearShaft = smoothstep(nearHW + 0.002, nearHW - 0.0015, abs(nearA)) * smoothstep(nearTop + 0.003, nearTop - 0.002, y);
  float nearCap = smoothstep(nearHW + 0.010, nearHW + 0.006, abs(nearA)) * step(nearTop - 0.011, y) * step(y, nearTop + 0.005);
  float nearPlinth = smoothstep(nearHW + 0.009, nearHW + 0.005, abs(nearA)) * step(-0.36, y) * step(y, -0.32);
  float nearMask = max(max(nearShaft, nearCap), nearPlinth);
  float flute = 0.5 + 0.5 * cos((nearA / nearHW) * 3.14159 * 5.0);
  // Sunlit cyan rim on the water-facing edge of each fluted column
  float rimLit = smoothstep(nearHW * 0.2, nearHW, nearA) * 0.45 + flute * 0.4;
  vec3 pillarCol = mix(vec3(0.006, 0.022, 0.052), vec3(0.024, 0.085, 0.155), rimLit * smoothstep(-0.38, nearTop, y));
  col = mix(col, pillarCol, nearMask * 0.68);

  // Subtle sunken stone seabed silhouette & abyssal depth mist below
  float floorH = -0.34 + 0.022 * fbm(vec3(xz * 4.0, 2.1));
  col = mix(col, abyss, smoothstep(floorH + 0.03, floorH - 0.05, y) * 0.85);

  gl_FragColor = vec4(col, 1.0);
}`;

// 5. GRANDE ECLIPSE — Hades' Greatest Eclipse: razor-sharp black sun, sculpted gold/violet corona & aligned planets
const ECLIPSE_FRAGMENT = COMMON_GLSL + /* glsl */ `
void main() {
  vec3 d = normalize(vWorld - cameraPosition);
  vec3 n = rotY(d, -uTime * 0.002);

  // Deep obsidian-violet Hades void (dark enough for maximum Gold Cloth & header contrast)
  float horizon = 1.0 - abs(d.y);
  vec3 col = mix(vec3(0.004, 0.003, 0.012), vec3(0.016, 0.008, 0.034), pow(horizon, 2.5));

  // Brooding dark indigo & royal-violet cosmic storm clouds
  float c1 = fbm(n * 2.6 + vec3(uTime * 0.006, 0.0, -uTime * 0.004));
  float c2 = fbm(n * 5.8 + 9.2);
  float cloud = pow(max(c1 - 0.36, 0.0) * 1.85, 2.2);
  vec3 darkViolet = vec3(0.14, 0.052, 0.27);
  vec3 moodyIndigo = vec3(0.055, 0.060, 0.19);
  col += mix(moodyIndigo, darkViolet, smoothstep(0.34, 0.72, c2)) * cloud * (0.58 + 0.45 * uCosmo);

  // Sparse cold stars in the eclipse void
  float st = starLayer(n, 240.0, 0.08, 0.14) * 0.8 + starLayer(n, 130.0, 0.035, 0.10) * 1.15;
  vec3 starsCol = vec3(0.78, 0.80, 0.96) * st;

  // The Greatest Eclipse framed cleanly below the top-right header (visible in both desktop & portrait!)
  vec3 sunDir = normalize(vec3(-0.42, -0.095, -0.902));
  vec3 t1 = normalize(cross(sunDir, vec3(0.0, 1.0, 0.0)));
  vec3 t2 = cross(sunDir, t1);
  float ca = dot(d, sunDir);

  if (ca > 0.75) {
    vec3 q = d - sunDir * ca;
    vec2 p = vec2(dot(q, t1), dot(q, t2));
    float r = length(p);
    float ang = atan(p.y, p.x);
    float R = 0.044;

    // Razor-sharp pitch-black eclipsed sun disc
    float umbraMask = smoothstep(R + 0.0018, R - 0.0010, r);

    // Sculpted radial corona streamers (kept below bloom blow-out so the black sun stays pitch-black!)
    float stream1 = fbm(vec3(cos(ang) * 2.8, sin(ang) * 2.8, r * 4.5 - uTime * 0.09));
    float stream2 = fbm(vec3(cos(ang * 2.0 + 1.2) * 3.8, sin(ang * 2.0 + 1.2) * 3.8, 5.0 + uTime * 0.06));
    float streamers = 0.42 + 0.88 * pow(stream1 * 0.65 + stream2 * 0.35, 1.7);

    float outR = max(0.0, r - R);
    float innerRing = exp(-abs(r - R) * 210.0) * 1.15;
    float corona = exp(-outR * 22.0) * streamers * (1.0 - umbraMask);
    float outerHalo = exp(-outR * 7.5) * (0.48 + 0.52 * stream1) * (1.0 - umbraMask);

    // Subtle molten-gold diamond-ring gleam on the lower-left limb facing the armor
    vec2 flarePos = vec2(-0.78, -0.62) * R;
    float df = length(p - flarePos);
    float diamond = exp(-df * df * 11000.0) * 1.15 + exp(-df * 68.0) * 0.42;

    // Tilted ecliptic band + 3 shadowed aligned planets with crisp golden crescent rims
    vec2 ecliptic = normalize(vec2(0.84, 0.54));
    vec2 eclNorm = vec2(-ecliptic.y, ecliptic.x);
    float eclBand = exp(-pow(dot(p, eclNorm) / 0.026, 2.0)) * exp(-abs(dot(p, ecliptic)) * 3.8);
    col += vec3(0.34, 0.16, 0.48) * eclBand * 0.30;

    float planetMask = 0.0;
    float planetRim = 0.0;
    for (int i = 0; i < 3; i++) {
      float offset = (i == 0) ? -0.105 : (i == 1 ? 0.095 : 0.158);
      float pr = (i == 0) ? 0.011 : (i == 1 ? 0.0085 : 0.0062);
      vec2 pp = p - ecliptic * offset;
      float pd = length(pp);
      planetMask = max(planetMask, smoothstep(pr + 0.0014, pr - 0.0008, pd));
      float towardSun = max(0.0, dot(normalize(pp + 1e-5), -normalize(ecliptic * offset)));
      planetRim += exp(-abs(pd - pr) * 520.0) * pow(towardSun, 1.6);
    }

    vec3 goldCorona = vec3(0.98, 0.68, 0.25);
    vec3 amberMid = vec3(0.82, 0.44, 0.18);
    vec3 violetOut = vec3(0.42, 0.19, 0.68);
    vec3 eclipseCol = goldCorona * (innerRing + diamond)
                    + mix(amberMid, violetOut, smoothstep(0.0, 0.11, outR)) * corona * 0.88
                    + violetOut * outerHalo * 0.46;

    float occ = max(umbraMask, planetMask);
    col += starsCol * (1.0 - occ);
    col = mix(col, vec3(0.002, 0.002, 0.007), occ);
    col += eclipseCol * (1.0 + 0.55 * uCosmo) * (1.0 - occ);
    col += vec3(0.95, 0.66, 0.28) * planetRim * 0.72;
  } else {
    col += starsCol;
  }

  gl_FragColor = vec4(col, 1.0);
}`;

const FRAGMENTS: Record<BackgroundId, string> = {
  cosmos: COSMOS_FRAGMENT,
  sanctuary: SANCTUARY_FRAGMENT,
  asgard: ASGARD_FRAGMENT,
  poseidon: POSEIDON_FRAGMENT,
  eclipse: ECLIPSE_FRAGMENT,
};

const STAR_VERTEX = /* glsl */ `
attribute float aSize;
attribute float aPhase;
attribute vec3 aColor;
uniform float uTime;
uniform float uPixelRatio;
uniform float uCosmo;
uniform float uMode;
varying vec3 vColor;
varying float vGlint;
varying float vBubble;
void main() {
  vec3 p = position;
  float tw = 0.62 + 0.38 * sin(uTime * (0.7 + aPhase * 2.6) + aPhase * 37.0);
  vColor = aColor * tw * (1.0 + uCosmo * 0.6);
  vGlint = step(5.0, aSize);
  vBubble = 0.0;
  float sz = aSize * uPixelRatio * (0.8 + 0.35 * tw);

  if (uMode > 0.5 && uMode < 1.5) {
    // Sanctuary: quiet twilight stars above, gentle rising warm temple embers below
    if (p.y < -6.0) {
      float cycle = fract(aPhase + uTime * 0.035);
      p.y = mix(-24.0, 2.0, cycle);
      p.x += sin(uTime * 0.6 + aPhase * 31.0) * 1.2;
      float fade = sin(cycle * 3.14159);
      vColor = vec3(1.0, 0.70, 0.28) * fade * (0.55 + 0.5 * uCosmo);
      vGlint = 0.0;
      sz = (1.6 + aPhase * 2.2) * uPixelRatio;
    } else {
      vColor *= 0.62;
    }
  } else if (uMode > 1.5 && uMode < 2.5) {
    // Asgard: crisp arctic stars + drifting crystalline ice/snowfall
    if (aPhase > 0.55) {
      float cycle = fract(aPhase * 3.1 + uTime * (0.032 + fract(aPhase * 7.0) * 0.025));
      p.y = mix(22.0, -24.0, cycle);
      p.x += sin(uTime * 0.75 + aPhase * 43.0) * 1.6;
      p.z += cos(uTime * 0.55 + aPhase * 29.0) * 1.6;
      float fade = sin(cycle * 3.14159);
      vColor = vec3(0.74, 0.92, 1.0) * fade * (0.55 + 0.35 * uCosmo);
      vGlint = 0.0;
      sz = (1.8 + fract(aPhase * 13.0) * 2.4) * uPixelRatio;
    } else {
      vColor = vec3(0.76, 0.90, 1.0) * tw * (0.75 + 0.45 * uCosmo);
    }
  } else if (uMode > 2.5 && uMode < 3.5) {
    // Poseidon: gentle translucent bubbles rising through the Underwater Temple
    float cycle = fract(aPhase + uTime * (0.025 + fract(aPhase * 5.0) * 0.025));
    p.y = mix(-26.0, 18.0, cycle);
    p.x += sin(uTime * 0.8 + aPhase * 51.0) * 1.1;
    p.z += cos(uTime * 0.7 + aPhase * 37.0) * 1.1;
    float fade = sin(cycle * 3.14159);
    float keep = step(0.45, aPhase);
    vColor = vec3(0.56, 0.86, 1.0) * fade * keep * (0.48 + 0.45 * uCosmo);
    vGlint = 0.0;
    vBubble = 1.0;
    sz = (2.4 + fract(aPhase * 11.0) * 4.0) * uPixelRatio * keep;
  } else if (uMode > 3.5) {
    // Greatest Eclipse: sparse deep-void stars + drifting amber/violet cosmic embers (occluded by the black sun)
    if (aPhase > 0.65) {
      float cycle = fract(aPhase * 2.3 + uTime * 0.030);
      p.y = mix(-24.0, 14.0, cycle);
      p.x += sin(uTime * 0.5 + aPhase * 23.0) * 1.4;
      float fade = sin(cycle * 3.14159);
      vec3 sparkCol = aPhase > 0.82 ? vec3(0.98, 0.68, 0.28) : vec3(0.68, 0.46, 0.96);
      vColor = sparkCol * fade * (0.58 + 0.55 * uCosmo);
      vGlint = 0.0;
      sz = (1.6 + fract(aPhase * 9.0) * 2.4) * uPixelRatio;
    } else {
      vColor *= 0.48;
    }
    vec3 eclipseDir = normalize(vec3(-0.42, -0.095, -0.902));
    if (dot(normalize(p), eclipseDir) > 0.9988) {
      vColor = vec3(0.0);
      sz = 0.0;
    }
  }

  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = sz;
}`;

const STAR_FRAGMENT = /* glsl */ `
varying vec3 vColor;
varying float vGlint;
varying float vBubble;
void main() {
  vec2 p = gl_PointCoord * 2.0 - 1.0;
  float a;
  if (vBubble > 0.5) {
    float r = length(p);
    if (r > 1.0) discard;
    float rim = exp(-pow((r - 0.74) / 0.16, 2.0));
    float spec = exp(-dot(p - vec2(-0.28, -0.28), p - vec2(-0.28, -0.28)) * 18.0);
    a = rim * 0.62 + spec * 0.75;
  } else {
    float core = exp(-dot(p, p) * (vGlint > 0.5 ? 26.0 : 7.0));
    // four-pointed sparkle on the brightest stars
    float rays = vGlint * (exp(-abs(p.x) * 22.0) * exp(-p.y * p.y * 2.2) + exp(-abs(p.y) * 22.0) * exp(-p.x * p.x * 2.2));
    a = core + rays * 0.85;
  }
  if (a < 0.004) discard;
  gl_FragColor = vec4(vColor * a, 1.0);
}`;

function starField(count: number): THREE.BufferGeometry {
  const pos = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);
  const size = new Float32Array(count);
  const phase = new Float32Array(count);
  const c = new THREE.Color();
  const bandN = new THREE.Vector3(0.22, 0.93, 0.3).normalize();
  const v = new THREE.Vector3();
  for (let i = 0; i < count; i++) {
    // a third of the stars crowd the band of the Milky Way
    for (let k = 0; k < 8; k++) {
      v.set(Math.random() * 2 - 1, Math.random() * 2 - 1, Math.random() * 2 - 1);
      if (v.lengthSq() > 1 || v.lengthSq() < 1e-4) continue;
      v.normalize();
      if (i % 3 !== 0 || Math.abs(v.dot(bandN)) < 0.28) break;
    }
    const r = 34 + Math.random() * 12;
    pos.set([v.x * r, v.y * r, v.z * r], i * 3);
    const roll = Math.random();
    const s = roll < 0.86 ? 1.1 + Math.random() * 1.2 : roll < 0.985 ? 2.4 + Math.random() * 1.8 : 6 + Math.random() * 9;
    size[i] = s;
    phase[i] = Math.random();
    const warm = Math.random();
    if (warm < 0.12) c.set('#ffe0a0');
    else if (warm < 0.2) c.set('#d6b8ff');
    else c.setHSL(0.58 + Math.random() * 0.06, 0.55, 0.78 + Math.random() * 0.2);
    const k = s > 5 ? 1.6 : 0.45 + Math.random() * 0.75;
    col.set([c.r * k, c.g * k, c.b * k], i * 3);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('aColor', new THREE.BufferAttribute(col, 3));
  g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
  g.setAttribute('aPhase', new THREE.BufferAttribute(phase, 1));
  return g;
}

/** rich: full detail (galaxies, more octaves and stars); otherwise a lighter sky for phones. */
export function createSky(rich: boolean): Sky {
  const time = { value: 0 };
  const cosmo = { value: 0 };
  const mode = { value: 0 };
  const defines = { OCTAVES: rich ? 5 : 3, ...(rich ? { GALAXIES: '' } : {}) };
  const materials = new Map<BackgroundId, THREE.ShaderMaterial>();
  const materialFor = (id: BackgroundId) => {
    let m = materials.get(id);
    if (!m) {
      m = new THREE.ShaderMaterial({
        uniforms: { uTime: time, uCosmo: cosmo },
        vertexShader: DOME_VERTEX,
        fragmentShader: FRAGMENTS[id],
        defines,
        side: THREE.BackSide,
        depthWrite: false,
        depthTest: false,
      });
      materials.set(id, m);
    }
    return m;
  };

  let current: BackgroundId = 'cosmos';
  const dome = new THREE.Mesh(new THREE.SphereGeometry(60, 48, 24), materialFor('cosmos'));
  dome.renderOrder = -1000;
  dome.frustumCulled = false;
  dome.userData['sky'] = true;
  dome.raycast = () => undefined;

  const pixelRatio = { value: 1 };
  const stars = new THREE.Points(
    starField(rich ? 7000 : 3200),
    new THREE.ShaderMaterial({
      uniforms: { uTime: time, uPixelRatio: pixelRatio, uCosmo: cosmo, uMode: mode },
      vertexShader: STAR_VERTEX,
      fragmentShader: STAR_FRAGMENT,
      blending: THREE.AdditiveBlending,
      transparent: true,
      depthWrite: false,
    }),
  );
  stars.renderOrder = -900;
  stars.frustumCulled = false;
  stars.raycast = () => undefined;

  return {
    dome,
    stars,
    setBackground(id) {
      if (id === current) return;
      current = id;
      dome.material = materialFor(id);
      mode.value = MODE_INDEX[id];
      stars.rotation.y = 0;
    },
    update(t, level, pr) {
      time.value = t;
      cosmo.value = level;
      pixelRatio.value = pr;
      // Only Cosmos slowly rotates the star field as a whole; the other realms animate their own particles
      stars.rotation.y = current === 'cosmos' ? t * 0.0035 : 0;
    },
    dispose() {
      dome.geometry.dispose();
      for (const m of materials.values()) m.dispose();
      materials.clear();
      stars.geometry.dispose();
      stars.material.dispose();
    },
  };
}
