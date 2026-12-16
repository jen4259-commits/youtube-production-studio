/**
 * CrUsH-3D Facial Animation & Lip-Sync Engine (Noctis-0)
 * ======================================================
 * Production-ready ES module interoperable with Perplexity CV009 `cv_runtime.js`
 * and Vesper Embodiment 008 `ryanCharacter.js`.
 *
 * Features:
 *  - Full ARKit-52 + Oculus-15 viseme weight management across all 6 CV009 morph meshes
 *  - Ryan's 6 canonical expressions + all 12 CV009 cast expressions
 *  - Smooth eased transitions (>= 300 ms minimum per Ryan 001 contract)
 *  - Procedural involuntary blinking (asymmetric close/open + natural double-blinks)
 *  - Subtle eye micro-saccades and gaze-to-ARKit eye-look coupling
 *  - Real-time lip-sync via Rhubarb mouth cues OR direct text-to-viseme phoneme estimation
 *  - Reduced-motion accessibility compliance (calm static key-poses + caption tags)
 */

export const ARKIT_52 = [
  'browDownLeft', 'browDownRight', 'browInnerUp', 'browOuterUpLeft', 'browOuterUpRight',
  'cheekPuff', 'cheekSquintLeft', 'cheekSquintRight',
  'eyeBlinkLeft', 'eyeBlinkRight', 'eyeLookDownLeft', 'eyeLookDownRight',
  'eyeLookInLeft', 'eyeLookInRight', 'eyeLookOutLeft', 'eyeLookOutRight',
  'eyeLookUpLeft', 'eyeLookUpRight', 'eyeSquintLeft', 'eyeSquintRight',
  'eyeWideLeft', 'eyeWideRight', 'jawForward', 'jawLeft', 'jawOpen', 'jawRight',
  'mouthClose', 'mouthDimpleLeft', 'mouthDimpleRight', 'mouthFrownLeft', 'mouthFrownRight',
  'mouthFunnel', 'mouthLeft', 'mouthLowerDownLeft', 'mouthLowerDownRight',
  'mouthPressLeft', 'mouthPressRight', 'mouthPucker', 'mouthRight',
  'mouthRollLower', 'mouthRollUpper', 'mouthShrugLower', 'mouthShrugUpper',
  'mouthSmileLeft', 'mouthSmileRight', 'mouthStretchLeft', 'mouthStretchRight',
  'mouthUpperUpLeft', 'mouthUpperUpRight', 'noseSneerLeft', 'noseSneerRight', 'tongueOut',
];

export const VISEMES_OCULUS_15 = [
  'viseme_sil', 'viseme_PP', 'viseme_FF', 'viseme_TH', 'viseme_DD',
  'viseme_kk', 'viseme_CH', 'viseme_SS', 'viseme_nn', 'viseme_RR',
  'viseme_aa', 'viseme_E', 'viseme_I', 'viseme_O', 'viseme_U',
];

export const ALL_MORPH_KEYS = [...ARKIT_52, ...VISEMES_OCULUS_15];

export const RHUBARB_TO_VISEME = {
  A: 'viseme_PP',
  B: 'viseme_kk',
  C: 'viseme_E',
  D: 'viseme_aa',
  E: 'viseme_O',
  F: 'viseme_U',
  G: 'viseme_FF',
  H: 'viseme_nn',
  X: 'viseme_sil',
};

export const RYAN_CANONICAL_EXPRESSIONS = {
  calm_attentive: {
    captionTag: '[attentively]',
    weights: { browInnerUp: 0.12, mouthSmileLeft: 0.16, mouthSmileRight: 0.16, eyeSquintLeft: 0.08, eyeSquintRight: 0.08 },
  },
  warm_smile: {
    captionTag: '[warmly]',
    weights: { mouthSmileLeft: 0.55, mouthSmileRight: 0.55, cheekSquintLeft: 0.35, cheekSquintRight: 0.35, eyeSquintLeft: 0.18, eyeSquintRight: 0.18 },
  },
  thoughtful_focus: {
    captionTag: '[thoughtfully]',
    weights: { browDownLeft: 0.18, browDownRight: 0.18, mouthPressLeft: 0.14, mouthPressRight: 0.14, mouthPucker: 0.08 },
  },
  amused_smirk: {
    captionTag: '[with a dry smile]',
    weights: { mouthSmileRight: 0.45, mouthSmileLeft: 0.16, browOuterUpRight: 0.22, mouthDimpleRight: 0.18 },
  },
  reassuring_nod: {
    captionTag: '[reassuringly]',
    weights: { mouthSmileLeft: 0.32, mouthSmileRight: 0.32, eyeSquintLeft: 0.12, eyeSquintRight: 0.12, browInnerUp: 0.06 },
  },
  director_ready: {
    captionTag: '[ready on set]',
    weights: { browInnerUp: 0.15, mouthSmileLeft: 0.24, mouthSmileRight: 0.24, eyeWideLeft: 0.1, eyeWideRight: 0.1, jawOpen: 0.04 },
  },
};

export const CV009_CAST_EXPRESSIONS = {
  neutral: { captionTag: '[neutral]', weights: {} },
  happy: { captionTag: '[happily]', weights: { mouthSmileLeft: 0.85, mouthSmileRight: 0.85, cheekSquintLeft: 0.45, cheekSquintRight: 0.45, eyeSquintLeft: 0.28, eyeSquintRight: 0.28 } },
  laugh: { captionTag: '[laughing]', weights: { mouthSmileLeft: 0.95, mouthSmileRight: 0.95, jawOpen: 0.42, cheekSquintLeft: 0.65, cheekSquintRight: 0.65, eyeSquintLeft: 0.55, eyeSquintRight: 0.55 } },
  sad: { captionTag: '[sadly]', weights: { mouthFrownLeft: 0.75, mouthFrownRight: 0.75, browInnerUp: 0.75, mouthShrugLower: 0.35 } },
  angry: { captionTag: '[sternly]', weights: { browDownLeft: 0.9, browDownRight: 0.9, noseSneerLeft: 0.45, noseSneerRight: 0.45, mouthPressLeft: 0.45, mouthPressRight: 0.45, eyeSquintLeft: 0.35, eyeSquintRight: 0.35 } },
  surprised: { captionTag: '[surprised]', weights: { browInnerUp: 0.95, browOuterUpLeft: 0.95, browOuterUpRight: 0.95, eyeWideLeft: 0.85, eyeWideRight: 0.85, jawOpen: 0.45 } },
  skeptical: { captionTag: '[skeptically]', weights: { browOuterUpLeft: 0.85, browDownRight: 0.55, mouthLeft: 0.35, mouthPressRight: 0.35 } },
  disgusted: { captionTag: '[unimpressed]', weights: { noseSneerLeft: 0.85, noseSneerRight: 0.85, mouthUpperUpLeft: 0.55, mouthUpperUpRight: 0.55, browDownLeft: 0.35, browDownRight: 0.35 } },
  wink: { captionTag: '[winking]', weights: { eyeBlinkLeft: 1.0, mouthSmileLeft: 0.55, mouthSmileRight: 0.28, cheekSquintLeft: 0.55 } },
  comedic_shock: { captionTag: '[shocked]', weights: { eyeWideLeft: 0.95, eyeWideRight: 0.95, jawOpen: 0.85, browInnerUp: 0.95, browOuterUpLeft: 0.95, browOuterUpRight: 0.95, mouthFunnel: 0.28 } },
  smirk: { captionTag: '[smirking]', weights: { mouthSmileRight: 0.65, mouthDimpleRight: 0.45, browOuterUpRight: 0.28 } },
  thinking: { captionTag: '[thinking]', weights: { eyeLookUpLeft: 0.42, eyeLookUpRight: 0.42, mouthPucker: 0.25, browInnerUp: 0.25, mouthLeft: 0.22 } },
};

export const ALL_EXPRESSIONS = {
  ...CV009_CAST_EXPRESSIONS,
  ...RYAN_CANONICAL_EXPRESSIONS,
};

// Jaw coupling per viseme so speech moves the lower jaw naturally without teeth/tongue clipping
const VISEME_JAW_COUPLING = {
  viseme_sil: 0.0,
  viseme_PP: 0.02,
  viseme_FF: 0.06,
  viseme_TH: 0.14,
  viseme_DD: 0.16,
  viseme_kk: 0.18,
  viseme_CH: 0.12,
  viseme_SS: 0.08,
  viseme_nn: 0.12,
  viseme_RR: 0.15,
  viseme_aa: 0.38,
  viseme_E: 0.26,
  viseme_I: 0.18,
  viseme_O: 0.30,
  viseme_U: 0.20,
};

function clamp01(v) {
  if (!Number.isFinite(v)) return 0;
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

function smoothstep(t) {
  const x = clamp01(t);
  return x * x * (3 - 2 * x);
}

// Deterministic lightweight PRNG so tests and multi-employee schedules are reproducible
function mulberry32(seed) {
  let a = seed >>> 0;
  return function next() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Convert plain English dialogue text into a lightweight timed Oculus-15 viseme track
 * when offline Rhubarb JSON is not precomputed (e.g., live Gemini/Ollama dialogue).
 */
export function textToVisemeTrack(text, durationSeconds = null) {
  const clean = String(text || '').trim().toLowerCase();
  if (!clean) return [{ start: 0, end: 0.1, viseme: 'viseme_sil', intensity: 0 }];

  const tokens = [];
  for (let i = 0; i < clean.length; i++) {
    const ch = clean[i];
    const pair = clean.slice(i, i + 2);
    if (pair === 'th') { tokens.push('viseme_TH'); i++; continue; }
    if (pair === 'ch' || pair === 'sh' || pair === 'zh') { tokens.push('viseme_CH'); i++; continue; }
    if (pair === 'oo' || pair === 'ou') { tokens.push('viseme_U'); i++; continue; }
    if (pair === 'ee' || pair === 'ea') { tokens.push('viseme_I'); i++; continue; }

    if (/[pbm]/.test(ch)) tokens.push('viseme_PP');
    else if (/[fv]/.test(ch)) tokens.push('viseme_FF');
    else if (/[td]/.test(ch)) tokens.push('viseme_DD');
    else if (/[kgcqx]/.test(ch)) tokens.push('viseme_kk');
    else if (/[sz]/.test(ch)) tokens.push('viseme_SS');
    else if (/[nl]/.test(ch)) tokens.push('viseme_nn');
    else if (ch === 'r') tokens.push('viseme_RR');
    else if (ch === 'a') tokens.push('viseme_aa');
    else if (ch === 'e') tokens.push('viseme_E');
    else if (/[iy]/.test(ch)) tokens.push('viseme_I');
    else if (ch === 'o') tokens.push('viseme_O');
    else if (/[uw]/.test(ch)) tokens.push('viseme_U');
    else if (/[.,!?;:]/.test(ch)) tokens.push('viseme_sil', 'viseme_sil');
    else if (/\s/.test(ch)) tokens.push('viseme_sil');
  }

  // Collapse adjacent identical visemes except punctuation pauses
  const compressed = [];
  for (const v of tokens) {
    if (!compressed.length || compressed[compressed.length - 1] !== v) {
      compressed.push(v);
    }
  }
  if (!compressed.length) compressed.push('viseme_sil');

  const estimatedDuration = durationSeconds && durationSeconds > 0
    ? durationSeconds
    : Math.max(0.4, compressed.length * 0.085);
  const step = estimatedDuration / compressed.length;

  return compressed.map((viseme, idx) => ({
    start: Number((idx * step).toFixed(4)),
    end: Number(((idx + 1) * step).toFixed(4)),
    viseme,
    intensity: viseme === 'viseme_sil' ? 0.0 : 0.85,
  }));
}

export class CrUsH3DFacialAnimator {
  constructor({
    characterId = 'CRUSH3D-RYAN-001',
    defaultExpression = 'calm_attentive',
    reducedMotion = false,
    seed = 42,
    blinkIntervalMin = 3.1,
    blinkIntervalMax = 5.6,
  } = {}) {
    this.characterId = characterId;
    this.reducedMotion = Boolean(reducedMotion);
    this.rng = mulberry32(seed);
    this.blinkIntervalMin = blinkIntervalMin;
    this.blinkIntervalMax = blinkIntervalMax;

    this.weights = Object.fromEntries(ALL_MORPH_KEYS.map((k) => [k, 0]));
    this.baseWeights = Object.fromEntries(ALL_MORPH_KEYS.map((k) => [k, 0]));
    this.startWeights = Object.fromEntries(ALL_MORPH_KEYS.map((k) => [k, 0]));
    this.targetWeights = Object.fromEntries(ALL_MORPH_KEYS.map((k) => [k, 0]));

    this.currentExpression = defaultExpression;
    this.currentCaptionTag = ALL_EXPRESSIONS[defaultExpression]?.captionTag || '[neutral]';
    this.transitionElapsed = 1;
    this.transitionDuration = 0.35;

    // Blink state
    this.blinkTimer = 0;
    this.nextBlinkAt = this._sampleBlinkInterval();
    this.blinkPhase = -1; // -1 = idle, >=0 = active blink time in seconds
    this.blinkDuration = 0.15;
    this.doubleBlinkQueued = false;

    // Micro-saccade state
    this.saccadeTimer = 0;
    this.nextSaccadeAt = 1.2 + this.rng() * 1.8;
    this.saccadeYaw = 0;
    this.saccadePitch = 0;
    this.targetSaccadeYaw = 0;
    this.targetSaccadePitch = 0;

    // External gaze target in normalized eye-space [-1, 1]
    this.gazeYaw = 0;
    this.gazePitch = 0;

    // Lip-sync state
    this.visemeTrack = null;
    this.lipSyncTime = 0;
    this.isSpeaking = false;
    this.audioRms = 0;

    this.setExpression(defaultExpression, { durationMs: 0 });
  }

  _sampleBlinkInterval() {
    return this.blinkIntervalMin + this.rng() * (this.blinkIntervalMax - this.blinkIntervalMin);
  }

  setReducedMotion(enabled) {
    this.reducedMotion = Boolean(enabled);
    if (this.reducedMotion) {
      this.blinkPhase = -1;
      this.saccadeYaw = 0;
      this.saccadePitch = 0;
    }
  }

  /**
   * Transition to a named expression (Ryan's 6 canonical OR CV009's 12 cast expressions).
   * Enforces Ryan 001's 300 ms minimum transition when durationMs > 0.
   */
  setExpression(name, { durationMs = 350, intensity = 1.0 } = {}) {
    const preset = ALL_EXPRESSIONS[name] || ALL_EXPRESSIONS.neutral;
    this.currentExpression = name in ALL_EXPRESSIONS ? name : 'neutral';
    this.currentCaptionTag = preset.captionTag;

    const clampedIntensity = clamp01(intensity);
    for (const k of ARKIT_52) {
      this.startWeights[k] = this.baseWeights[k];
      this.targetWeights[k] = clamp01((preset.weights[k] || 0) * clampedIntensity);
    }

    if (durationMs <= 0) {
      for (const k of ARKIT_52) this.baseWeights[k] = this.targetWeights[k];
      this.transitionElapsed = 1;
      this.transitionDuration = 0.3;
    } else {
      const safeMs = Math.max(300, durationMs);
      this.transitionElapsed = 0;
      this.transitionDuration = safeMs / 1000;
    }

    return {
      expression: this.currentExpression,
      captionTag: this.currentCaptionTag,
      transitionDurationMs: Math.round(this.transitionDuration * 1000),
    };
  }

  setGaze(yawNormalized = 0, pitchNormalized = 0) {
    this.gazeYaw = Math.max(-1, Math.min(1, yawNormalized));
    this.gazePitch = Math.max(-1, Math.min(1, pitchNormalized));
  }

  /** Load a Rhubarb Lip Sync JSON ({ mouthCues: [{ start, end, value }] }) */
  startRhubarbLipSync(rhubarbJson) {
    const cues = Array.isArray(rhubarbJson?.mouthCues) ? rhubarbJson.mouthCues : [];
    this.visemeTrack = cues.map((c) => ({
      start: Number(c.start) || 0,
      end: Number(c.end) || 0,
      viseme: RHUBARB_TO_VISEME[c.value] || 'viseme_sil',
      intensity: c.value === 'X' ? 0 : 0.9,
    }));
    this.lipSyncTime = 0;
    this.isSpeaking = this.visemeTrack.length > 0;
  }

  /** Load plain text dialogue and synthesize a timed Oculus-15 viseme timeline */
  startTextLipSync(text, durationSeconds = null) {
    this.visemeTrack = textToVisemeTrack(text, durationSeconds);
    this.lipSyncTime = 0;
    this.isSpeaking = true;
    return this.visemeTrack;
  }

  stopLipSync() {
    this.visemeTrack = null;
    this.lipSyncTime = 0;
    this.isSpeaking = false;
    this.audioRms = 0;
  }

  setAudioEnvelope(rms01) {
    this.audioRms = clamp01(rms01);
  }

  /**
   * Advance facial animation by `dt` seconds.
   * Returns a fresh snapshot of all 67 morph weights guaranteed in [0, 1] with zero NaNs.
   */
  update(dt) {
    const safeDt = Number.isFinite(dt) && dt > 0 ? Math.min(dt, 0.1) : 0;

    // 1. Expression interpolation
    if (this.transitionElapsed < this.transitionDuration) {
      this.transitionElapsed = Math.min(this.transitionDuration, this.transitionElapsed + safeDt);
      const alpha = smoothstep(this.transitionElapsed / this.transitionDuration);
      for (const k of ARKIT_52) {
        this.baseWeights[k] = this.startWeights[k] + (this.targetWeights[k] - this.startWeights[k]) * alpha;
      }
    }

    // Copy base weights into output buffer
    for (const k of ARKIT_52) {
      this.weights[k] = this.baseWeights[k];
    }
    for (const v of VISEMES_OCULUS_15) {
      this.weights[v] = 0;
    }

    // 2. Procedural involuntary blinking & micro-saccades (disabled in reducedMotion)
    if (!this.reducedMotion) {
      // Blinking (suppressed when winking)
      if (this.currentExpression !== 'wink') {
        if (this.blinkPhase < 0) {
          this.blinkTimer += safeDt;
          if (this.blinkTimer >= this.nextBlinkAt) {
            this.blinkPhase = 0;
            this.blinkTimer = 0;
            this.doubleBlinkQueued = this.rng() < 0.18;
          }
        } else {
          this.blinkPhase += safeDt;
          const half = this.blinkDuration * 0.42; // faster close, slightly softer open
          let blinkVal = 0;
          if (this.blinkPhase < half) {
            blinkVal = smoothstep(this.blinkPhase / half);
          } else if (this.blinkPhase < this.blinkDuration) {
            blinkVal = 1 - smoothstep((this.blinkPhase - half) / (this.blinkDuration - half));
          } else {
            this.blinkPhase = -1;
            this.nextBlinkAt = this.doubleBlinkQueued ? 0.16 : this._sampleBlinkInterval();
            this.doubleBlinkQueued = false;
          }
          this.weights.eyeBlinkLeft = clamp01(Math.max(this.weights.eyeBlinkLeft, blinkVal));
          this.weights.eyeBlinkRight = clamp01(Math.max(this.weights.eyeBlinkRight, blinkVal));
        }
      }

      // Subtle eye micro-saccades
      this.saccadeTimer += safeDt;
      if (this.saccadeTimer >= this.nextSaccadeAt) {
        this.saccadeTimer = 0;
        this.nextSaccadeAt = 0.9 + this.rng() * 2.1;
        this.targetSaccadeYaw = (this.rng() - 0.5) * 0.16;
        this.targetSaccadePitch = (this.rng() - 0.5) * 0.10;
      }
      const saccadeLerp = 1 - Math.exp(-12 * safeDt);
      this.saccadeYaw += (this.targetSaccadeYaw - this.saccadeYaw) * saccadeLerp;
      this.saccadePitch += (this.targetSaccadePitch - this.saccadePitch) * saccadeLerp;
    }

    // 3. Gaze + micro-saccade -> ARKit eyeLook weights
    const eyeYaw = Math.max(-1, Math.min(1, this.gazeYaw + (this.reducedMotion ? 0 : this.saccadeYaw)));
    const eyePitch = Math.max(-1, Math.min(1, this.gazePitch + (this.reducedMotion ? 0 : this.saccadePitch)));

    if (eyeYaw > 0) {
      // Looking right: left eye looks IN, right eye looks OUT
      this.weights.eyeLookInLeft = clamp01(Math.max(this.weights.eyeLookInLeft, eyeYaw * 0.65));
      this.weights.eyeLookOutRight = clamp01(Math.max(this.weights.eyeLookOutRight, eyeYaw * 0.65));
    } else if (eyeYaw < 0) {
      const mag = -eyeYaw;
      this.weights.eyeLookOutLeft = clamp01(Math.max(this.weights.eyeLookOutLeft, mag * 0.65));
      this.weights.eyeLookInRight = clamp01(Math.max(this.weights.eyeLookInRight, mag * 0.65));
    }
    if (eyePitch > 0) {
      this.weights.eyeLookUpLeft = clamp01(Math.max(this.weights.eyeLookUpLeft, eyePitch * 0.55));
      this.weights.eyeLookUpRight = clamp01(Math.max(this.weights.eyeLookUpRight, eyePitch * 0.55));
    } else if (eyePitch < 0) {
      const mag = -eyePitch;
      this.weights.eyeLookDownLeft = clamp01(Math.max(this.weights.eyeLookDownLeft, mag * 0.55));
      this.weights.eyeLookDownRight = clamp01(Math.max(this.weights.eyeLookDownRight, mag * 0.55));
    }

    // 4. Real-time Lip-Sync (visemes + jaw co-articulation + subtle brow emphasis)
    let activeViseme = 'viseme_sil';
    let visemeGain = 0;

    if (this.isSpeaking && this.visemeTrack && this.visemeTrack.length > 0) {
      this.lipSyncTime += safeDt;
      const lastCue = this.visemeTrack[this.visemeTrack.length - 1];
      if (this.lipSyncTime >= lastCue.end) {
        this.isSpeaking = false;
      } else {
        const cue = this.visemeTrack.find((c) => this.lipSyncTime >= c.start && this.lipSyncTime < c.end);
        if (cue) {
          activeViseme = cue.viseme;
          // Envelope fade-in/out at cue edges for smooth co-articulation
          const cueDur = Math.max(0.02, cue.end - cue.start);
          const localT = (this.lipSyncTime - cue.start) / cueDur;
          const env = Math.sin(Math.PI * clamp01(localT));
          const audioBoost = this.audioRms > 0 ? 0.5 + 0.5 * this.audioRms : 1.0;
          visemeGain = clamp01(cue.intensity * (0.35 + 0.65 * env) * audioBoost);
        }
      }
    } else if (this.audioRms > 0.05) {
      // Fallback envelope-driven lip-sync when only live audio RMS is provided
      activeViseme = this.audioRms > 0.45 ? 'viseme_aa' : 'viseme_E';
      visemeGain = clamp01(this.audioRms * 0.85);
    }

    if (activeViseme !== 'viseme_sil' && visemeGain > 0) {
      this.weights[activeViseme] = visemeGain;
      const jawAdd = (VISEME_JAW_COUPLING[activeViseme] || 0.15) * visemeGain;
      this.weights.jawOpen = clamp01(Math.max(this.weights.jawOpen, jawAdd));
      // Subtle expressive brow lift while speaking (disabled in reducedMotion)
      if (!this.reducedMotion) {
        this.weights.browInnerUp = clamp01(this.weights.browInnerUp + visemeGain * 0.08);
      }
    } else {
      this.weights.viseme_sil = 1.0;
    }

    return { ...this.weights };
  }

  /**
   * Apply current morph weights directly to any Three.js character hierarchy
   * (compatible with CV009 `cv_runtime.js` 6-mesh structure: body, brows, lashes, eyes, teeth, tongue).
   */
  applyToThreeRoot(root) {
    let appliedCount = 0;
    if (!root || typeof root.traverse !== 'function') return appliedCount;
    root.traverse((node) => {
      if (node.morphTargetDictionary && node.morphTargetInfluences) {
        for (const [key, index] of Object.entries(node.morphTargetDictionary)) {
          if (key in this.weights) {
            node.morphTargetInfluences[index] = this.weights[key];
            appliedCount++;
          }
        }
      }
    });
    return appliedCount;
  }
}
