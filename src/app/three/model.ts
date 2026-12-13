// Contract between a cloth's procedural model and the viewer. The viewer only knows this.
import type * as THREE from 'three';
import type { ClothId, FormId } from '../core/state/viewer-state';
import type { V3 } from './kit/geometry';
import type { MaterialBank } from './materials';
import type { Pose } from './pose';

/** Articulation channels (0..1), eased by the viewer toward each form's targets. */
export interface Channels {
  wings: number;
  draw: number;
}

export interface BuiltPiece {
  root: THREE.Object3D;
  /** Updates internal articulations (feathers, bow string). */
  apply?: (ch: Channels) => void;
}

export type BodyForm = Exclude<FormId, 'box'>;

export interface PieceModel {
  id: string;
  build(bank: MaterialBank, owner: string): BuiltPiece;
  poses: Record<BodyForm, Pose>;
  /** Pin anchor in the piece's local frame. */
  hotspot: V3;
  /** Assembly order in each form (lower lands first). */
  order: number;
  /** Extra displacement added to the automatic exploded-view offset. */
  explode?: Partial<Record<BodyForm, V3>>;
  /** Structural parts (the object frame) stay put in the exploded view. */
  anchor?: boolean;
}

export interface ClothModel {
  id: ClothId;
  pieces: PieceModel[];
  channels: Record<FormId, Channels>;
  /** Camera target and distance per form. */
  view: Record<FormId, { target: V3; dist: number }>;
  /** Relief for the front of the Pandora box. */
  emblem(): THREE.BufferGeometry[];
  /** Sculpted Pandora box parts, each with its origin on its hinge (falls back to the built-in box). */
  boxParts?: () => BoxParts | null;
}

export interface BoxParts {
  body: THREE.Object3D;
  lid: THREE.Object3D;
  front: THREE.Object3D;
}
