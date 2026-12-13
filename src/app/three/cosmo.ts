// Cosmo: golden sparks that rise from the cloth when it moves or when the visitor raises it.
import * as THREE from 'three';

const VERT = /* glsl */ `
  attribute float aLife;
  attribute float aSize;
  uniform float uScale;
  varying float vLife;
  void main() {
    vLife = aLife;
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_PointSize = aSize * uScale / max(0.1, -mv.z);
    gl_Position = projectionMatrix * mv;
  }
`;
const FRAG = /* glsl */ `
  uniform vec3 uColor;
  varying float vLife;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float a = smoothstep(0.5, 0.0, d);
    a *= a;
    vec3 c = mix(uColor, vec3(1.0, 0.96, 0.82), a * 0.7);
    gl_FragColor = vec4(c * a * vLife * 1.8, 1.0);
  }
`;

export class Cosmo {
  readonly points: THREE.Points;
  private readonly n = 1200;
  private readonly pos: Float32Array;
  private readonly vel: Float32Array;
  private readonly life: Float32Array;
  private readonly decay: Float32Array;
  private readonly size: Float32Array;
  private cursor = 0;
  private readonly mat: THREE.ShaderMaterial;
  private ambientAcc = 0;

  constructor() {
    this.pos = new Float32Array(this.n * 3);
    this.vel = new Float32Array(this.n * 3);
    this.life = new Float32Array(this.n);
    this.decay = new Float32Array(this.n);
    this.size = new Float32Array(this.n);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('aLife', new THREE.BufferAttribute(this.life, 1).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('aSize', new THREE.BufferAttribute(this.size, 1));
    this.mat = new THREE.ShaderMaterial({
      vertexShader: VERT,
      fragmentShader: FRAG,
      uniforms: { uColor: { value: new THREE.Color('#ffae2e') }, uScale: { value: 300 } },
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    this.points = new THREE.Points(g, this.mat);
    this.points.frustumCulled = false;
    this.points.raycast = () => undefined;
  }

  /** Point sizes are in metres; converts them to pixels for the current drawing buffer. */
  setScale(pixelHeight: number, fovDeg: number) {
    this.mat.uniforms['uScale'].value = pixelHeight / (2 * Math.tan((fovDeg * Math.PI) / 360));
  }

  emit(center: THREE.Vector3, radius: number, count: number, speed = 0.6) {
    for (let k = 0; k < count; k++) {
      const i = this.cursor;
      this.cursor = (this.cursor + 1) % this.n;
      const dir = new THREE.Vector3().randomDirection();
      const r = radius * Math.cbrt(Math.random());
      this.pos.set([center.x + dir.x * r, center.y + dir.y * r, center.z + dir.z * r], i * 3);
      const s = speed * (0.4 + Math.random() * 0.8);
      this.vel.set([dir.x * s, dir.y * s * 0.6 + 0.25 * speed, dir.z * s], i * 3);
      this.life[i] = 1;
      this.decay[i] = 0.55 + Math.random() * 0.7;
      this.size[i] = 0.012 + Math.random() * 0.03;
    }
    (this.points.geometry.getAttribute('aSize') as THREE.BufferAttribute).needsUpdate = true;
  }

  /** Slow fireflies around the cloth, `rate` per second inside a box. */
  ambient(dt: number, box: THREE.Box3, rate: number) {
    if (box.isEmpty()) return;
    this.ambientAcc += dt * rate;
    const c = new THREE.Vector3();
    while (this.ambientAcc >= 1) {
      this.ambientAcc -= 1;
      c.set(
        THREE.MathUtils.lerp(box.min.x, box.max.x, Math.random()),
        THREE.MathUtils.lerp(box.min.y, box.max.y, Math.random()),
        THREE.MathUtils.lerp(box.min.z, box.max.z, Math.random()),
      );
      this.emit(c, 0.05, 1, 0.12);
    }
  }

  update(dt: number) {
    const drag = Math.pow(0.35, dt);
    for (let i = 0; i < this.n; i++) {
      if (this.life[i] <= 0) continue;
      const j = i * 3;
      this.vel[j + 1] += 0.18 * dt;
      this.vel[j] *= drag;
      this.vel[j + 2] *= drag;
      this.pos[j] += this.vel[j] * dt;
      this.pos[j + 1] += this.vel[j + 1] * dt;
      this.pos[j + 2] += this.vel[j + 2] * dt;
      this.life[i] = Math.max(0, this.life[i] - dt * this.decay[i]);
    }
    const g = this.points.geometry;
    (g.getAttribute('position') as THREE.BufferAttribute).needsUpdate = true;
    (g.getAttribute('aLife') as THREE.BufferAttribute).needsUpdate = true;
  }

  dispose() {
    this.points.geometry.dispose();
    this.mat.dispose();
  }
}
