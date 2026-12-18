/**
 * Ryan draft gesture polish — maps Noctis RYAN_GEST_* IDs to local draft playback.
 * Does not substitute likeness. Uses approved expression/gesture contract names only.
 */

export const RYAN_GESTURE_CATALOG = {
  RYAN_IDLE_CALM_01: { duration_s: 6.0, loop: true, reducedMotion: 'static_pose' },
  RYAN_GEST_WELCOME_01: { duration_s: 2.2, loop: false, reducedMotion: 'static_pose' },
  RYAN_GEST_LISTEN_01: { duration_s: 1.8, loop: false, reducedMotion: 'static_pose' },
  RYAN_GEST_MARK_01: { duration_s: 2.0, loop: false, reducedMotion: 'static_pose' },
  RYAN_GEST_FRAME_01: { duration_s: 2.4, loop: false, reducedMotion: 'static_pose' },
  RYAN_GEST_CUE_01: { duration_s: 1.5, loop: false, reducedMotion: 'static_pose' }
};

export function createRyanGestureController(ryanCharacter, options = {}) {
  let current = null;
  let t = 0;
  const reducedMotion = options.reducedMotion === true;

  function play(clipId) {
    const spec = RYAN_GESTURE_CATALOG[clipId];
    if (!spec) return { ok: false, reason: 'unknown_clip', clipId };
    current = { clipId, spec, t: 0 };
    t = 0;
    if (ryanCharacter?.playGesture) ryanCharacter.playGesture(clipId, { loop: spec.loop });
    return { ok: true, clipId, duration_s: spec.duration_s, reducedMotion };
  }

  function applyExpression(weights) {
    if (ryanCharacter?.applyExpression) ryanCharacter.applyExpression(weights);
  }

  function update(dt) {
    if (!current) return;
    t += dt;
    current.t = t;
    if (!current.spec.loop && t >= current.spec.duration_s) current = null;
  }

  function getState() {
    return current ? { clipId: current.clipId, t: current.t, reducedMotion } : null;
  }

  return { play, applyExpression, update, getState, catalog: RYAN_GESTURE_CATALOG };
}
