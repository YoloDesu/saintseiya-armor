// Screen-space ink: draws lines where view-space normals or depth break, for the anime finish
// and the technical drawing. It replaces per-mesh EdgesGeometry, whose CPU cost grows with the
// triangle count (the sculpted model has millions) and froze the page for seconds.
import * as THREE from 'three';
import { FullScreenQuad, Pass } from 'three/addons/postprocessing/Pass.js';

const VERTEX = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;

const FRAGMENT = /* glsl */ `
#include <packing>
uniform sampler2D tColor;
uniform sampler2D tNormal;
uniform sampler2D tDepth;
uniform vec2 texel;
uniform vec3 inkColor;
uniform float strength;
uniform float cameraNear;
uniform float cameraFar;
varying vec2 vUv;

float viewDepth(vec2 uv) {
  float z = texture2D(tDepth, uv).x;
  return -perspectiveDepthToViewZ(z, cameraNear, cameraFar);
}

vec3 viewNormal(vec2 uv) {
  return texture2D(tNormal, uv).xyz * 2.0 - 1.0;
}

void main() {
  vec4 base = texture2D(tColor, vUv);
  vec3 n0 = viewNormal(vUv);
  float d0 = viewDepth(vUv);
  float crease = 0.0;
  float step = 0.0;
  for (int i = 0; i < 4; i++) {
    vec2 o = i == 0 ? vec2(texel.x, 0.0) : i == 1 ? vec2(-texel.x, 0.0) : i == 2 ? vec2(0.0, texel.y) : vec2(0.0, -texel.y);
    vec3 n = viewNormal(vUv + o);
    float d = viewDepth(vUv + o);
    crease = max(crease, 1.0 - dot(n0, n));
    step = max(step, abs(d - d0) / max(d0, 1e-3));
  }
  float ink = smoothstep(0.18, 0.55, crease) + smoothstep(0.006, 0.02, step);
  gl_FragColor = vec4(mix(base.rgb, inkColor, clamp(ink, 0.0, 1.0) * strength), base.a);
}`;

export class InkPass extends Pass {
  readonly color = new THREE.Color('#2a1602');
  strength = 0.9;
  private readonly target: THREE.WebGLRenderTarget;
  private readonly normals = new THREE.MeshNormalMaterial({ side: THREE.DoubleSide });
  private readonly material: THREE.ShaderMaterial;
  private readonly quad: FullScreenQuad;
  private readonly hidden: THREE.Object3D[] = [];
  private readonly savedClear = new THREE.Color();

  constructor(private readonly scene: THREE.Scene, private readonly camera: THREE.PerspectiveCamera) {
    super();
    this.target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType });
    this.target.depthTexture = new THREE.DepthTexture(1, 1);
    this.material = new THREE.ShaderMaterial({
      uniforms: {
        tColor: { value: null },
        tNormal: { value: this.target.texture },
        tDepth: { value: this.target.depthTexture },
        texel: { value: new THREE.Vector2(1, 1) },
        inkColor: { value: this.color },
        strength: { value: this.strength },
        cameraNear: { value: camera.near },
        cameraFar: { value: camera.far },
      },
      vertexShader: VERTEX,
      fragmentShader: FRAGMENT,
      depthTest: false,
      depthWrite: false,
    });
    this.quad = new FullScreenQuad(this.material);
  }

  override setSize(width: number, height: number) {
    this.target.setSize(width, height);
    (this.material.uniforms['texel'].value as THREE.Vector2).set(1 / width, 1 / height);
  }

  override render(renderer: THREE.WebGLRenderer, writeBuffer: THREE.WebGLRenderTarget, readBuffer: THREE.WebGLRenderTarget) {
    // normals and depth of the meshes only: stars, particles and the grid would draw ink too
    this.scene.traverseVisible((o) => {
      if ((o as THREE.Points).isPoints || (o as THREE.Line).isLine || (o as THREE.Sprite).isSprite || o.userData['sky']) this.hidden.push(o);
    });
    for (const o of this.hidden) o.visible = false;
    const background = this.scene.background;
    const override = this.scene.overrideMaterial;
    const alpha = renderer.getClearAlpha();
    renderer.getClearColor(this.savedClear);
    this.scene.background = null;
    this.scene.overrideMaterial = this.normals;
    renderer.setRenderTarget(this.target);
    renderer.setClearColor(0x8080ff, 1);
    renderer.clear();
    renderer.render(this.scene, this.camera);
    this.scene.overrideMaterial = override;
    this.scene.background = background;
    renderer.setClearColor(this.savedClear, alpha);
    for (const o of this.hidden) o.visible = true;
    this.hidden.length = 0;

    const u = this.material.uniforms;
    u['tColor'].value = readBuffer.texture;
    u['strength'].value = this.strength;
    u['cameraNear'].value = this.camera.near;
    u['cameraFar'].value = this.camera.far;
    renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer);
    this.quad.render(renderer);
  }

  override dispose() {
    this.target.dispose();
    this.normals.dispose();
    this.material.dispose();
    this.quad.dispose();
  }
}
