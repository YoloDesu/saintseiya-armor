// The cosmos behind the Sanctuary: a procedural sky dome (nebulae, the band of the Milky Way,
// slowly turning spiral galaxies and a dust of faint stars) under a field of sharp twinkling
// stars, the brightest drawn as four-pointed sparkles. Everything drifts slowly; raising the
// cosmo brightens it. The dome is a ShaderMaterial, so the viewer's clipping plane under the
// plinth does not cut it.
import * as THREE from 'three';

export interface Sky {
  dome: THREE.Mesh<THREE.SphereGeometry, THREE.ShaderMaterial>;
  stars: THREE.Points<THREE.BufferGeometry, THREE.ShaderMaterial>;
  update(t: number, cosmo: number, pixelRatio: number): void;
  dispose(): void;
}

const DOME_VERTEX = /* glsl */ `
varying vec3 vWorld;
void main() {
  vec4 w = modelMatrix * vec4(position, 1.0);
  vWorld = w.xyz;
  gl_Position = projectionMatrix * viewMatrix * w;
}`;

const DOME_FRAGMENT = /* glsl */ `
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

const STAR_VERTEX = /* glsl */ `
attribute float aSize;
attribute float aPhase;
attribute vec3 aColor;
uniform float uTime;
uniform float uPixelRatio;
uniform float uCosmo;
varying vec3 vColor;
varying float vGlint;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mv;
  float tw = 0.62 + 0.38 * sin(uTime * (0.7 + aPhase * 2.6) + aPhase * 37.0);
  vColor = aColor * tw * (1.0 + uCosmo * 0.6);
  vGlint = step(5.0, aSize);
  gl_PointSize = aSize * uPixelRatio * (0.8 + 0.35 * tw);
}`;

const STAR_FRAGMENT = /* glsl */ `
varying vec3 vColor;
varying float vGlint;
void main() {
  vec2 p = gl_PointCoord * 2.0 - 1.0;
  float core = exp(-dot(p, p) * (vGlint > 0.5 ? 26.0 : 7.0));
  // four-pointed sparkle on the brightest stars
  float rays = vGlint * (exp(-abs(p.x) * 22.0) * exp(-p.y * p.y * 2.2) + exp(-abs(p.y) * 22.0) * exp(-p.x * p.x * 2.2));
  float a = core + rays * 0.85;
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
  const dome = new THREE.Mesh(
    new THREE.SphereGeometry(60, 48, 24),
    new THREE.ShaderMaterial({
      uniforms: { uTime: time, uCosmo: cosmo },
      vertexShader: DOME_VERTEX,
      fragmentShader: DOME_FRAGMENT,
      defines: { OCTAVES: rich ? 5 : 3, ...(rich ? { GALAXIES: '' } : {}) },
      side: THREE.BackSide,
      depthWrite: false,
      depthTest: false,
    }),
  );
  dome.renderOrder = -1000;
  dome.frustumCulled = false;
  dome.userData['sky'] = true;
  dome.raycast = () => undefined;

  const pixelRatio = { value: 1 };
  const stars = new THREE.Points(
    starField(rich ? 7000 : 3200),
    new THREE.ShaderMaterial({
      uniforms: { uTime: time, uPixelRatio: pixelRatio, uCosmo: cosmo },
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
    update(t, level, pr) {
      time.value = t;
      cosmo.value = level;
      pixelRatio.value = pr;
      stars.rotation.y = t * 0.0035;
    },
    dispose() {
      dome.geometry.dispose();
      dome.material.dispose();
      stars.geometry.dispose();
      stars.material.dispose();
    },
  };
}
