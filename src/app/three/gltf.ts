// Loads Draco-compressed GLB assets made by tools/blender (decoder files live in public/draco).
import type * as THREE from 'three';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

let draco: DRACOLoader | null = null;

export async function loadScene(url: string): Promise<THREE.Group> {
  const loader = new GLTFLoader();
  if (!draco) {
    draco = new DRACOLoader();
    draco.setDecoderPath(new URL('draco/', document.baseURI).href);
  }
  loader.setDRACOLoader(draco);
  const gltf = await loader.loadAsync(new URL(url, document.baseURI).href);
  return gltf.scene;
}
