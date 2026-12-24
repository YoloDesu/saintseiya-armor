// Contract between a cloth's procedural model and the viewer. The viewer only knows this.
import type * as THREE from 'three';
import type { ClothId, FormId } from '../core/state/viewer-state';
import type { V3 } from './kit/geometry';
import type { MaterialBank } from './materials';
import type { Pose } from './pose';

/** Articulation channels (0..1), eased by the viewer toward each form's targets. */
export interface Channels {
  /** Feathers fanned along the wing's arm: 0 folded in the box, 1 on the totem. */
  wings: number;
  /** The bow's string pulled back: 0 slack, 1 full draw (below 0 it swings past its rest). */
  draw: number;
  /** The object form's articulations: knees, ankles, the skirt over the horse's back. */
  totem: number;
  /** The worn archer's: the plates under the pauldrons follow the raised arms. */
  archer: number;
}

/** How a form shoots its arrow (the viewer's shoot()). */
export interface ShotModel {
  /** The arrow's piece: it rides the string, flies off along `aim` and forms again on the string. */
  arrow: string;
  /** The bow's piece: it rocks forward on the grip after the release. */
  bow: string;
  /** Direction of the shot in the form's space. */
  aim: V3;
  /** How far the string's middle travels from full draw to its rest (m). */
  travel: number;
  /**
   * Where the pieces of the draw hand go with the hand at `pull` along the arrow: 1 at full draw, more
   * behind it (the follow-through after the release), less ahead of it (reaching for the string). None
   * when the arm is part of a frame and cannot move.
   */
  hand?: (pull: number) => Record<string, Pose>;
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
  /** The forms that can shoot their arrow. */
  shots?: Partial<Record<BodyForm, ShotModel>>;
}

export interface BoxParts {
  body: THREE.Object3D;
  lid: THREE.Object3D;
  front: THREE.Object3D;
}
