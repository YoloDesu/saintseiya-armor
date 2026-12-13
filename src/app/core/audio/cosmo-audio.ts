// Interface sounds synthesised with WebAudio (no audio files): a soft tick for buttons, a metallic
// clink when a piece lands and a rising chord when the cosmo burns.
import { Injectable, inject } from '@angular/core';
import { ViewerState } from '../state/viewer-state';

@Injectable({ providedIn: 'root' })
export class CosmoAudio {
  private readonly state = inject(ViewerState);
  private ctx: AudioContext | null = null;
  private master: GainNode | null = null;
  private lastClink = 0;

  private audio(): AudioContext | null {
    if (!this.state.sound()) return null;
    if (!this.ctx) {
      const Ctor = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Ctor) return null;
      this.ctx = new Ctor();
      this.master = this.ctx.createGain();
      this.master.gain.value = 0.32;
      this.master.connect(this.ctx.destination);
    }
    if (this.ctx.state === 'suspended') void this.ctx.resume();
    return this.ctx;
  }

  tick() {
    const a = this.audio();
    if (!a || !this.master) return;
    const t = a.currentTime;
    const o = a.createOscillator();
    const g = a.createGain();
    o.type = 'sine';
    o.frequency.setValueAtTime(1480, t);
    o.frequency.exponentialRampToValueAtTime(980, t + 0.06);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.18, t + 0.005);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.09);
    o.connect(g).connect(this.master);
    o.start(t);
    o.stop(t + 0.1);
  }

  clink() {
    const a = this.audio();
    if (!a || !this.master) return;
    const now = a.currentTime;
    if (now - this.lastClink < 0.04) return;
    this.lastClink = now;
    const base = 1800 + Math.random() * 900;
    for (const [mul, vol] of [[1, 0.16], [2.76, 0.07], [5.4, 0.035]] as const) {
      const o = a.createOscillator();
      const g = a.createGain();
      o.type = 'triangle';
      o.frequency.value = base * mul;
      g.gain.setValueAtTime(0.0001, now);
      g.gain.exponentialRampToValueAtTime(vol, now + 0.004);
      g.gain.exponentialRampToValueAtTime(0.0001, now + 0.45 / mul + 0.1);
      o.connect(g).connect(this.master);
      o.start(now);
      o.stop(now + 0.6);
    }
  }

  cosmo() {
    const a = this.audio();
    if (!a || !this.master) return;
    const t = a.currentTime;
    const bus = a.createGain();
    bus.gain.setValueAtTime(0.0001, t);
    bus.gain.exponentialRampToValueAtTime(0.22, t + 0.6);
    bus.gain.exponentialRampToValueAtTime(0.0001, t + 3.2);
    const lp = a.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.setValueAtTime(500, t);
    lp.frequency.exponentialRampToValueAtTime(4200, t + 1.2);
    bus.connect(lp).connect(this.master);
    for (const f of [220, 277.18, 329.63, 440, 554.37]) {
      for (const detune of [-6, 6]) {
        const o = a.createOscillator();
        o.type = 'sawtooth';
        o.frequency.value = f;
        o.detune.value = detune;
        const g = a.createGain();
        g.gain.value = 0.07;
        o.connect(g).connect(bus);
        o.start(t);
        o.stop(t + 3.3);
      }
    }
    for (let k = 0; k < 7; k++) setTimeout(() => this.clink(), 250 + k * 170);
  }
}
