/**
 * CrUsH-3D HQ Animated Employee Behavior FSM & Natural Movement Controller (Noctis-0)
 * ===================================================================================
 * Reusable behavior, natural procedural movement, and identity-governance runtime
 * for Ryan (CRUSH3D-RYAN-001) and all CV009 CrUsH-3D HQ cast employees.
 *
 * Designed for the shared 53-bone CV009 `game_engine` skeleton and interoperates with:
 *  - Perplexity CV009 `cv_runtime.js` (adaptClip, dress, SecondaryMotion)
 *  - Noctis-0 `crush3d_facial_animation_engine.mjs` (ARKit-52 + Oculus-15)
 *  - Noctis-0 `RYAN_VOICE_LOCK.json` (Orus fail-closed guard)
 *  - Perplexity `RYAN_BUILD_BLOCKED.json` (Ryan appearance approval guard)
 */

import { CrUsH3DFacialAnimator } from './crush3d_facial_animation_engine.mjs';

export const EMPLOYEE_STATES = Object.freeze({
  IDLE_AMBIENT: 'IDLE_AMBIENT',
  WORKSTATION_ACTIVE: 'WORKSTATION_ACTIVE',
  PATROL_WALK: 'PATROL_WALK',
  GREET_VISITOR: 'GREET_VISITOR',
  ATTENTIVE_LISTEN: 'ATTENTIVE_LISTEN',
  SPEAKING_DIALOGUE: 'SPEAKING_DIALOGUE',
  DIRECTOR_CUE: 'DIRECTOR_CUE',
  BREAK_RELAX: 'BREAK_RELAX',
  SAFE_STATIC_FALLBACK: 'SAFE_STATIC_FALLBACK',
});

export const RYAN_VOICE_LOCK_POLICY = Object.freeze({
  characterId: 'CRUSH3D-RYAN-001',
  voiceProfileId: 'CRUSH3D-RYAN-VOICE-ORUS-V1',
  provider: 'Google Gemini Speech Generation',
  voiceId: 'Orus',
  languageCode: 'en-US',
  speed: 1.0,
  pitchSemitones: 0.0,
  masterWavSha256: 'bd67d3768d55e39c33dee414c483677a6ebef93076d768f3c775397757b516c0',
  automaticVoiceSubstitution: false,
  failClosedOnUnavailable: true,
  notifyOnViolation: 'JinX',
});

export const RYAN_GESTURE_BRIDGE = Object.freeze({
  idle_breathing: { clipId: 'RYAN_IDLE_CALM_01', loop: true, crossfadeSec: 0.4 },
  listening_head_tilt: { clipId: 'RYAN_GEST_LISTEN_01', loop: false, crossfadeSec: 0.35 },
  open_hand_welcome: { clipId: 'RYAN_GEST_WELCOME_01', loop: false, crossfadeSec: 0.35 },
  rehearsal_cue_nod: { clipId: 'RYAN_GEST_CUE_01', loop: false, crossfadeSec: 0.3 },
  studio_point_mark: { clipId: 'RYAN_GEST_MARK_01', loop: false, crossfadeSec: 0.35 },
  camera_frame_hands: { clipId: 'RYAN_GEST_FRAME_01', loop: false, crossfadeSec: 0.35 },
});

const STATE_DEFAULT_EXPRESSION = {
  [EMPLOYEE_STATES.IDLE_AMBIENT]: 'calm_attentive',
  [EMPLOYEE_STATES.WORKSTATION_ACTIVE]: 'thoughtful_focus',
  [EMPLOYEE_STATES.PATROL_WALK]: 'calm_attentive',
  [EMPLOYEE_STATES.GREET_VISITOR]: 'warm_smile',
  [EMPLOYEE_STATES.ATTENTIVE_LISTEN]: 'calm_attentive',
  [EMPLOYEE_STATES.SPEAKING_DIALOGUE]: 'warm_smile',
  [EMPLOYEE_STATES.DIRECTOR_CUE]: 'director_ready',
  [EMPLOYEE_STATES.BREAK_RELAX]: 'reassuring_nod',
  [EMPLOYEE_STATES.SAFE_STATIC_FALLBACK]: 'calm_attentive',
};

const DEG2RAD = Math.PI / 180;
const MAX_HEAD_YAW_RAD = 42 * DEG2RAD;
const MAX_HEAD_PITCH_RAD = 22 * DEG2RAD;

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

/**
 * Fail-closed governance check for Ryan's locked voice (`Orus`).
 * Rejects any substitution, speed/pitch drift, or hash mismatch and falls back to caption-only mode.
 */
export function validateRyanVoiceLock(request = {}) {
  const violations = [];
  if (request.voiceId !== RYAN_VOICE_LOCK_POLICY.voiceId) {
    violations.push(`voice_id mismatch: expected "${RYAN_VOICE_LOCK_POLICY.voiceId}", got "${request.voiceId}"`);
  }
  if (request.speed !== undefined && Number(request.speed) !== RYAN_VOICE_LOCK_POLICY.speed) {
    violations.push(`speed alteration forbidden: expected ${RYAN_VOICE_LOCK_POLICY.speed}, got ${request.speed}`);
  }
  if (request.pitchSemitones !== undefined && Number(request.pitchSemitones) !== RYAN_VOICE_LOCK_POLICY.pitchSemitones) {
    violations.push(`pitch alteration forbidden: expected ${RYAN_VOICE_LOCK_POLICY.pitchSemitones}, got ${request.pitchSemitones}`);
  }
  if (request.masterWavSha256 && request.masterWavSha256 !== RYAN_VOICE_LOCK_POLICY.masterWavSha256) {
    violations.push('master WAV SHA-256 mismatch');
  }
  if (request.providerAvailable === false) {
    violations.push('Orus TTS provider unavailable');
  }

  if (violations.length > 0) {
    return {
      allowed: false,
      mode: 'CAPTION_ONLY_FAIL_CLOSED',
      notify: RYAN_VOICE_LOCK_POLICY.notifyOnViolation,
      violations,
    };
  }
  return {
    allowed: true,
    mode: 'AUDIO_ORUS_VERIFIED',
    voiceProfileId: RYAN_VOICE_LOCK_POLICY.voiceProfileId,
    violations: [],
  };
}

/**
 * Fail-closed identity guard ensuring STANDIN_NOT_RYAN is never promoted to Ryan_Approved.glb
 * without an explicit JenX approval record.
 */
export function validateRyanAppearanceIdentity(assetMeta = {}) {
  const filename = String(assetMeta.filename || '');
  const isStandIn = filename.toUpperCase().includes('STANDIN_NOT_RYAN') || assetMeta.isStandIn === true;
  const claimsApproved = filename === 'Ryan_Approved.glb' || assetMeta.approvedForProduction === true;
  const hasJenxApproval = Boolean(
    assetMeta.jenxApprovalRecord?.approvedBy === 'JenX'
    && assetMeta.jenxApprovalRecord?.appearanceApproved === true
    && Array.isArray(assetMeta.jenxApprovalRecord?.approvedReferenceIds)
    && assetMeta.jenxApprovalRecord.approvedReferenceIds.length > 0
  );

  if (claimsApproved && (!hasJenxApproval || isStandIn)) {
    return {
      allowed: false,
      status: 'BLOCKED_APPEARANCE_APPROVAL_REQUIRED',
      reason: 'Ryan_Approved.glb cannot be certified from a stand-in or without verified JenX appearance approval.',
    };
  }

  return {
    allowed: true,
    status: isStandIn ? 'CONTRACT_TEST_STANDIN_ONLY' : 'APPROVED_IDENTITY_VERIFIED',
    isStandIn,
  };
}

export class HQEmployeeAgent {
  constructor(profile) {
    this.id = profile.employeeId;
    this.displayName = profile.displayName;
    this.role = profile.role;
    this.zone = profile.zone;
    this.isRyan = profile.employeeId === 'CRUSH3D-RYAN-001';
    this.modelPath = profile.modelPath;
    this.identityStatus = profile.identityStatus || 'CV009_CAST_CANDIDATE';

    this.position = { x: profile.homePosition?.x || 0, y: 0, z: profile.homePosition?.z || 0 };
    this.homePosition = { ...this.position };
    this.facingYaw = profile.homeYaw || 0;
    this.walkSpeed = profile.walkSpeed || 1.25; // meters/sec

    this.reducedMotion = Boolean(profile.reducedMotion);
    this.breathRateHz = profile.breathRateHz || 0.24; // ~14.4 breaths/min
    this.breathPhase = profile.breathPhaseOffset || 0;
    this.swayPhase = (profile.breathPhaseOffset || 0) * 0.7;

    this.clipMap = {
      idle: profile.clips?.idle || 'RYAN_IDLE_CALM_01',
      workstation: profile.clips?.workstation || 'RYAN_IDLE_CALM_01',
      walk: profile.clips?.walk || 'walk',
      greet: profile.clips?.greet || 'RYAN_GEST_WELCOME_01',
      listen: profile.clips?.listen || 'RYAN_GEST_LISTEN_01',
      speak: profile.clips?.speak || 'RYAN_GEST_CUE_01',
      cue: profile.clips?.cue || 'RYAN_GEST_FRAME_01',
      mark: profile.clips?.mark || 'RYAN_GEST_MARK_01',
    };

    this.state = EMPLOYEE_STATES.IDLE_AMBIENT;
    this.stateElapsed = 0;
    this.activeClip = this.clipMap.idle;
    this.lastCrossfadeSec = 0.4;
    this.waypoint = null;
    this.gazeTargetWorld = null;
    this.reservedStationId = null;

    // Procedural bone offsets (radians / meters) applied on top of skeletal clip
    this.proceduralBones = {
      pelvisSwayX: 0,
      spine02Pitch: 0,
      spine03Pitch: 0,
      clavicleLift: 0,
      neckYaw: 0,
      neckPitch: 0,
      headYaw: 0,
      headPitch: 0,
    };

    this.facial = new CrUsH3DFacialAnimator({
      characterId: this.id,
      defaultExpression: profile.defaultExpression || 'calm_attentive',
      reducedMotion: this.reducedMotion,
      seed: profile.seed || 101,
    });

    this.clock = 0;
    this.stateHistory = [this.state];
  }

  setReducedMotion(enabled) {
    this.reducedMotion = Boolean(enabled);
    this.facial.setReducedMotion(this.reducedMotion);
    if (this.reducedMotion) {
      this.transitionTo(EMPLOYEE_STATES.SAFE_STATIC_FALLBACK);
    }
  }

  transitionTo(nextState, { expression = null, gesture = null, crossfadeSec = 0.35 } = {}) {
    if (!(nextState in EMPLOYEE_STATES)) {
      throw new Error(`Invalid HQ employee state: ${nextState}`);
    }
    this.state = nextState;
    this.stateElapsed = 0;
    this.stateHistory.push(nextState);
    this.lastCrossfadeSec = Math.max(0.3, crossfadeSec);

    if (this.reducedMotion || nextState === EMPLOYEE_STATES.SAFE_STATIC_FALLBACK) {
      const expr = expression || STATE_DEFAULT_EXPRESSION[nextState] || 'calm_attentive';
      this.activeClip = `static_${expr}_pose`;
      this.facial.setExpression(expr, { durationMs: 350 });
      return { state: this.state, clipId: this.activeClip, crossfadeSec: this.lastCrossfadeSec };
    }

    // Resolve animation clip
    if (gesture && RYAN_GESTURE_BRIDGE[gesture]) {
      this.activeClip = RYAN_GESTURE_BRIDGE[gesture].clipId;
    } else {
      switch (nextState) {
        case EMPLOYEE_STATES.WORKSTATION_ACTIVE: this.activeClip = this.clipMap.workstation; break;
        case EMPLOYEE_STATES.PATROL_WALK: this.activeClip = this.clipMap.walk; break;
        case EMPLOYEE_STATES.GREET_VISITOR: this.activeClip = this.clipMap.greet; break;
        case EMPLOYEE_STATES.ATTENTIVE_LISTEN: this.activeClip = this.clipMap.listen; break;
        case EMPLOYEE_STATES.SPEAKING_DIALOGUE: this.activeClip = this.clipMap.speak; break;
        case EMPLOYEE_STATES.DIRECTOR_CUE: this.activeClip = this.clipMap.cue; break;
        default: this.activeClip = this.clipMap.idle; break;
      }
    }

    const expr = expression || STATE_DEFAULT_EXPRESSION[nextState] || 'calm_attentive';
    this.facial.setExpression(expr, { durationMs: Math.round(this.lastCrossfadeSec * 1000) });

    return { state: this.state, clipId: this.activeClip, crossfadeSec: this.lastCrossfadeSec };
  }

  speak(text, { voiceRequest = null, expression = 'warm_smile', durationSeconds = null } = {}) {
    let voiceCheck = { allowed: true, mode: 'TEXT_OR_CAST_VOICE' };
    if (this.isRyan) {
      voiceCheck = validateRyanVoiceLock(
        voiceRequest || {
          voiceId: RYAN_VOICE_LOCK_POLICY.voiceId,
          speed: 1.0,
          pitchSemitones: 0.0,
          masterWavSha256: RYAN_VOICE_LOCK_POLICY.masterWavSha256,
          providerAvailable: true,
        }
      );
    }

    this.transitionTo(EMPLOYEE_STATES.SPEAKING_DIALOGUE, { expression });
    if (voiceCheck.allowed) {
      this.facial.startTextLipSync(text, durationSeconds);
    } else {
      // Fail-closed: caption-only mode (no unauthorized voice substitution)
      this.facial.stopLipSync();
    }
    return {
      employeeId: this.id,
      text,
      captionTag: this.facial.currentCaptionTag,
      voiceCheck,
    };
  }

  walkTo(targetPos) {
    this.waypoint = { x: targetPos.x, y: 0, z: targetPos.z };
    this.transitionTo(EMPLOYEE_STATES.PATROL_WALK);
  }

  lookAt(worldPos) {
    this.gazeTargetWorld = worldPos ? { x: worldPos.x, y: worldPos.y ?? 1.6, z: worldPos.z } : null;
  }

  update(dt) {
    const safeDt = Number.isFinite(dt) && dt > 0 ? Math.min(dt, 0.1) : 0;
    this.clock += safeDt;
    this.stateElapsed += safeDt;

    // 1. Waypoint locomotion
    if (this.state === EMPLOYEE_STATES.PATROL_WALK && this.waypoint) {
      const dx = this.waypoint.x - this.position.x;
      const dz = this.waypoint.z - this.position.z;
      const dist = Math.hypot(dx, dz);
      if (dist <= 0.08) {
        this.position.x = this.waypoint.x;
        this.position.z = this.waypoint.z;
        this.waypoint = null;
        this.transitionTo(EMPLOYEE_STATES.IDLE_AMBIENT);
      } else {
        const step = Math.min(dist, this.walkSpeed * safeDt);
        this.position.x += (dx / dist) * step;
        this.position.z += (dz / dist) * step;
        this.facingYaw = Math.atan2(dx, dz);
      }
    }

    // Return to idle when speech finishes
    if (this.state === EMPLOYEE_STATES.SPEAKING_DIALOGUE && !this.facial.isSpeaking && this.stateElapsed > 0.5) {
      this.transitionTo(EMPLOYEE_STATES.IDLE_AMBIENT);
    }

    // 2. Natural procedural movement (breathing, weight shift, ergonomic head/neck gaze)
    if (this.reducedMotion) {
      this.proceduralBones.pelvisSwayX = 0;
      this.proceduralBones.spine02Pitch = 0;
      this.proceduralBones.spine03Pitch = 0;
      this.proceduralBones.clavicleLift = 0;
      this.proceduralBones.neckYaw = 0;
      this.proceduralBones.neckPitch = 0;
      this.proceduralBones.headYaw = 0;
      this.proceduralBones.headPitch = 0;
      this.facial.setGaze(0, 0);
    } else {
      const breathWave = Math.sin(2 * Math.PI * this.breathRateHz * this.clock + this.breathPhase);
      const swayWave = Math.sin(2 * Math.PI * 0.11 * this.clock + this.swayPhase);
      const isStandingIdle = this.state === EMPLOYEE_STATES.IDLE_AMBIENT || this.state === EMPLOYEE_STATES.ATTENTIVE_LISTEN;

      this.proceduralBones.spine02Pitch = breathWave * 0.018;
      this.proceduralBones.spine03Pitch = breathWave * 0.024;
      this.proceduralBones.clavicleLift = breathWave * 0.012;
      this.proceduralBones.pelvisSwayX = isStandingIdle ? swayWave * 0.016 : 0;

      // Ergonomic head/neck gaze tracking
      let desiredYaw = 0;
      let desiredPitch = 0;
      if (this.gazeTargetWorld) {
        const gx = this.gazeTargetWorld.x - this.position.x;
        const gz = this.gazeTargetWorld.z - this.position.z;
        const gy = (this.gazeTargetWorld.y ?? 1.6) - 1.62; // eye height ~1.62m
        const horizDist = Math.max(0.25, Math.hypot(gx, gz));
        let relYaw = Math.atan2(gx, gz) - this.facingYaw;
        while (relYaw > Math.PI) relYaw -= 2 * Math.PI;
        while (relYaw < -Math.PI) relYaw += 2 * Math.PI;
        desiredYaw = clamp(relYaw, -MAX_HEAD_YAW_RAD, MAX_HEAD_YAW_RAD);
        desiredPitch = clamp(Math.atan2(gy, horizDist), -MAX_HEAD_PITCH_RAD, MAX_HEAD_PITCH_RAD);
      }

      const damp = 1 - Math.exp(-6.5 * safeDt);
      const targetHeadYaw = desiredYaw * 0.65;
      const targetNeckYaw = desiredYaw * 0.35;
      const targetHeadPitch = desiredPitch * 0.65;
      const targetNeckPitch = desiredPitch * 0.35;

      this.proceduralBones.headYaw += (targetHeadYaw - this.proceduralBones.headYaw) * damp;
      this.proceduralBones.neckYaw += (targetNeckYaw - this.proceduralBones.neckYaw) * damp;
      this.proceduralBones.headPitch += (targetHeadPitch - this.proceduralBones.headPitch) * damp;
      this.proceduralBones.neckPitch += (targetNeckPitch - this.proceduralBones.neckPitch) * damp;

      // Feed normalized gaze into facial eye-look blendshapes
      this.facial.setGaze(
        clamp(desiredYaw / MAX_HEAD_YAW_RAD, -1, 1),
        clamp(desiredPitch / MAX_HEAD_PITCH_RAD, -1, 1)
      );
    }

    const morphWeights = this.facial.update(safeDt);

    return {
      employeeId: this.id,
      state: this.state,
      activeClip: this.activeClip,
      position: { ...this.position },
      facingYaw: this.facingYaw,
      proceduralBones: { ...this.proceduralBones },
      captionTag: this.facial.currentCaptionTag,
      morphWeights,
    };
  }
}

/**
 * Coordinates an entire CrUsH-3D HQ floor of reusable animated employees:
 *  - Collision-safe workstation reservation
 *  - Visitor proximity greetings
 *  - Automatic conversational turn-taking (nearby staff look at & listen to the active speaker)
 */
export class HQFloorCoordinator {
  constructor(employees = [], workstations = []) {
    this.employees = new Map();
    for (const emp of employees) {
      this.employees.set(emp.id, emp);
    }
    this.workstations = new Map();
    for (const ws of workstations) {
      this.workstations.set(ws.stationId, { ...ws, occupiedBy: null });
    }
  }

  assignWorkstation(employeeId, stationId) {
    const emp = this.employees.get(employeeId);
    const ws = this.workstations.get(stationId);
    if (!emp || !ws) return false;
    if (ws.occupiedBy && ws.occupiedBy !== employeeId) return false;

    // Release previous station if any
    if (emp.reservedStationId && this.workstations.has(emp.reservedStationId)) {
      this.workstations.get(emp.reservedStationId).occupiedBy = null;
    }

    ws.occupiedBy = employeeId;
    emp.reservedStationId = stationId;
    emp.position.x = ws.position.x;
    emp.position.z = ws.position.z;
    emp.facingYaw = ws.facingYaw || 0;
    emp.lookAt(ws.monitorTarget || null);
    emp.transitionTo(EMPLOYEE_STATES.WORKSTATION_ACTIVE);
    return true;
  }

  triggerVisitorArrival(visitorPos, greetingRadiusMeters = 4.5) {
    const greetedBy = [];
    for (const emp of this.employees.values()) {
      const dist = Math.hypot(visitorPos.x - emp.position.x, visitorPos.z - emp.position.z);
      if (dist <= greetingRadiusMeters) {
        emp.lookAt(visitorPos);
        emp.transitionTo(EMPLOYEE_STATES.GREET_VISITOR, { expression: 'warm_smile' });
        greetedBy.push(emp.id);
      }
    }
    return greetedBy;
  }

  broadcastSpeakerTurn(speakerId, text, { listenRadiusMeters = 6.0, voiceRequest = null } = {}) {
    const speaker = this.employees.get(speakerId);
    if (!speaker) throw new Error(`Unknown speaker: ${speakerId}`);
    const speechResult = speaker.speak(text, { voiceRequest });

    const listeners = [];
    for (const emp of this.employees.values()) {
      if (emp.id === speakerId) continue;
      const dist = Math.hypot(speaker.position.x - emp.position.x, speaker.position.z - emp.position.z);
      if (dist <= listenRadiusMeters) {
        emp.lookAt({ x: speaker.position.x, y: 1.65, z: speaker.position.z });
        emp.transitionTo(EMPLOYEE_STATES.ATTENTIVE_LISTEN, { expression: 'calm_attentive' });
        listeners.push(emp.id);
      }
    }
    return { speechResult, listeners };
  }

  tick(dt) {
    const snapshots = {};
    for (const [id, emp] of this.employees.entries()) {
      snapshots[id] = emp.update(dt);
    }
    return snapshots;
  }
}
