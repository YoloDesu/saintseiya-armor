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
}

/** Where an articulated child of a piece goes, from its rest place (a node of the piece, by name). */
export interface JointPose {
  p: THREE.Vector3;
  q: THREE.Quaternion;
}

/** Where everything that moves in a shot goes at one moment of it. */
export interface ShotFrame {
  /** Pieces by id, in the form's space. */
  poses: Record<string, Pose>;
  /** Articulated children by piece id and node name (the plates of the pauldrons follow the arms). */
  joints: Record<string, Record<string, JointPose>>;
  /** Channels this moment holds, over the form's (the wings flaring at the release). */
  channels?: Partial<Channels>;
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
   * For a form that rests with the bow down (worn): the archer's body through the shot. `ready` runs
   * from the rest (0) to the stance with the arrow nocked (1); `pull` is the draw hand along the arrow
   * (0 on the slack string, 1 at full draw, more for the follow-through after the release); `reach` is
   * the bow arm, from the bow held in by the chest (0) to the arm outstretched (1). A form without it
   * (the totem) stands at full draw already and only lets go and draws again.
   */
  stance?: (ready: number, pull: number, reach: number) => ShotFrame;
}

export interface BuiltPiece {
  root: THREE.Object3D;
  /** Updates internal articulations (feathers, bow string). */
  apply?: (ch: Channels) => void;
  /** Puts articulated children at these places from their rest, over what apply() did (the shot). */
  joints?: (to: Record<string, JointPose>) => void;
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
