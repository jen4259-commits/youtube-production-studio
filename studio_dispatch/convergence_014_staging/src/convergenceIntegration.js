/**
 * OPERATION CONVERGENCE 014 — Unified Staging Integration Bridge
 * ==============================================================
 * Combines Vesper Quill's Operation First Contact (7-level HQ, 24 departments,
 * 24 workstations, 10 approved employee identities, polished Ryan gesture catalog)
 * with Noctis-0's facial animation engine, reusable HQ employee controller,
 * CV009 expression/gesture bridge, and 60 FPS real-WAV lip-sync track.
 *
 * Governance:
 *  - Preserves canonical 7-level HQ (floors 0-6) and 24 departments untouched
 *  - Ryan retains unrestricted floor access across all 7 levels
 *  - Ryan's unapproved appearance stays fail-closed BLOCKED without blocking the studio
 *  - Ryan's voice (Orus) stays fail-closed locked
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { EMPLOYEE_ROSTER } from './livingProductionSystem.js';
import { RYAN_GESTURE_CATALOG, createRyanGestureController } from './ryanGesturePolish.js';
import {
  ARKIT_52,
  VISEMES_OCULUS_15,
  ALL_MORPH_KEYS,
  RYAN_CANONICAL_EXPRESSIONS,
} from './noctis/crush3d_facial_animation_engine.mjs';
import {
  EMPLOYEE_STATES,
  RYAN_GESTURE_BRIDGE,
  RYAN_VOICE_LOCK_POLICY,
  validateRyanVoiceLock,
  validateRyanAppearanceIdentity,
  HQEmployeeAgent,
  HQFloorCoordinator,
} from './noctis/crush3d_hq_employee_controller.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ASSETS_DIR = path.resolve(__dirname, '../assets/noctis');

/** Canonical floor registry mirror (read-only reference aligned with hqElevatorAndFloors.js) */
export const CANONICAL_FLOOR_ELEVATIONS = Object.freeze({
  0: { id: 0, name: 'Lobby & Studio Operations', y: 0, executive: 'Cat' },
  1: { id: 1, name: 'Research & Asset Intelligence', y: 8, executive: 'Perplex' },
  2: { id: 2, name: 'Animation & Character Production', y: 16, executive: 'NOC' },
  3: { id: 3, name: 'Gaming & Immersive Experiences', y: 24, executive: 'Vesper Quill' },
  4: { id: 4, name: 'Engineering & Infrastructure', y: 32, executive: 'Orion Sterling' },
  5: { id: 5, name: 'Central Command & Production', y: 40, executive: 'JINX' },
  6: { id: 6, name: 'Executive Penthouse', y: 48, executive: 'JenX' },
});

/** Anchor coordinates aligned with Vesper's hqElevatorAndFloors.js EMPLOYEE_ANCHORS */
const CANONICAL_ANCHORS = {
  emp_jenx: { x: 0, z: -2, expression: 'director_ready', model: '02_Tier_browser/CV_Base_Female.browser.glb' },
  emp_jinx: { x: -3, z: 0, expression: 'thoughtful_focus', model: '02_Tier_browser/CV_Tasha_Athletic.browser.glb' },
  emp_orion: { x: 2, z: -1, expression: 'thoughtful_focus', model: '02_Tier_browser/CV_Marcus_Realistic.browser.glb' },
  emp_vesper: { x: -4, z: -2.2, expression: 'calm_attentive', model: '02_Tier_browser/CV_Mei_Realistic.browser.glb' },
  emp_noc: { x: 2, z: 1, expression: 'director_ready', model: '02_Tier_browser/CV_Dante_TallSlim.browser.glb' },
  emp_noctis: { x: -2, z: 2, expression: 'calm_attentive', model: '02_Tier_browser/CV_Dante_TallSlim.browser.glb' },
  emp_perplex: { x: 3, z: 2, expression: 'thoughtful_focus', model: '02_Tier_browser/CV_Hiro_Elder.browser.glb' },
  emp_cat: { x: -2, z: -3, expression: 'warm_smile', model: '02_Tier_browser/CV_Ruth_Elder.browser.glb' },
  emp_oompa: { x: 2.5, z: -3, expression: 'reassuring_nod', model: '02_Tier_browser/CV_Base_Male.browser.glb' },
  emp_ryan: { x: 0, z: -2, expression: 'calm_attentive', model: 'assets/noctis/STANDIN_NOT_RYAN_BROWSER_OPT.glb' },
};

export function loadConvergenceAssets() {
  const bridgePath = path.join(ASSETS_DIR, 'noctis_cv009_expression_gesture_bridge.json');
  const lipsyncPath = path.join(ASSETS_DIR, 'ryan_approved_master_lipsync_track_60fps.json');
  const auditPath = path.join(ASSETS_DIR, 'ryan_reference_audit_013.json');
  const standinGlbPath = path.join(ASSETS_DIR, 'STANDIN_NOT_RYAN_BROWSER_OPT.glb');

  return {
    expressionGestureBridge: JSON.parse(fs.readFileSync(bridgePath, 'utf8')),
    ryanLipSyncTrack: JSON.parse(fs.readFileSync(lipsyncPath, 'utf8')),
    ryanReferenceAudit: JSON.parse(fs.readFileSync(auditPath, 'utf8')),
    standinGlbPath,
  };
}

export function createConvergenceRuntime({
  nexus,
  activityUI,
  ryanCharacter = null,
  reducedMotion = false,
} = {}) {
  if (!nexus) throw new Error('createConvergenceRuntime requires a NeuralNexus instance');

  const assets = loadConvergenceAssets();
  const gestureController = createRyanGestureController(ryanCharacter, { reducedMotion });

  // Instantiate live animated agents for ALL 10 approved Vesper roster employees
  const agents = [];
  const floorByEmployee = new Map();

  EMPLOYEE_ROSTER.forEach((emp, idx) => {
    const anchor = CANONICAL_ANCHORS[emp.id] || { x: 0, z: 0, expression: 'calm_attentive', model: '02_Tier_browser/CV_Base_Male.browser.glb' };
    const isRyan = emp.id === 'emp_ryan';
    const agent = new HQEmployeeAgent({
      employeeId: emp.id,
      displayName: emp.name,
      role: emp.role,
      zone: emp.department,
      modelPath: anchor.model,
      identityStatus: isRyan ? 'STANDIN_ONLY_AWAITING_JENX_APPEARANCE_APPROVAL' : 'CANONICAL_HQ_EMPLOYEE',
      homePosition: { x: anchor.x, z: anchor.z },
      defaultExpression: anchor.expression,
      breathRateHz: 0.21 + (idx % 5) * 0.015,
      breathPhaseOffset: idx * 0.85,
      reducedMotion,
      seed: 1400 + idx,
    });
    // Ensure Ryan voice-lock applies on emp_ryan as well as CRUSH3D-RYAN-001
    if (isRyan) agent.isRyan = true;
    const floorInfo = CANONICAL_FLOOR_ELEVATIONS[emp.floor] || CANONICAL_FLOOR_ELEVATIONS[0];
    agent.position.y = floorInfo.y;
    floorByEmployee.set(emp.id, emp.floor);
    agents.push(agent);
  });

  // Map all 24 Neural Nexus workstations into the floor coordinator
  const nexusWorkstations = nexus.listWorkstations().map((w, idx) => ({
    stationId: w.id,
    department: w.department,
    floor: w.floor,
    position: {
      x: Number((((idx % 4) - 1.5) * 2.2).toFixed(2)),
      z: Number((Math.floor(idx / 4) * 1.4 - 3.5).toFixed(2)),
    },
    facingYaw: 0,
    monitorTarget: { x: 0, y: (CANONICAL_FLOOR_ELEVATIONS[w.floor]?.y || 0) + 1.45, z: 0 },
  }));

  const coordinator = new HQFloorCoordinator(agents, nexusWorkstations);

  // Telemetry & governance state
  const floorTransitions = [];
  const gestureEvents = [];
  const workstationEvents = [];
  let ryanAppearanceStatus = validateRyanAppearanceIdentity({
    filename: 'STANDIN_NOT_RYAN_BROWSER_OPT.glb',
    approvedForProduction: false,
  });

  // Real-WAV 60 FPS lip-sync playback cursor
  let lipSyncActive = false;
  let lipSyncFrameCursor = 0;
  let lastLipSyncFrame = null;

  /** Ryan retains unrestricted floor access across all 7 levels (0-6) */
  function canEmployeeNavigate(employeeId, targetFloor) {
    if (targetFloor < 0 || targetFloor > 6) return false;
    if (employeeId === 'emp_ryan' || employeeId === 'Ryan') return true;
    return coordinator.employees.has(employeeId);
  }

  function moveEmployeeToFloor(employeeId, targetFloor) {
    if (!canEmployeeNavigate(employeeId, targetFloor)) {
      return { ok: false, reason: 'navigation_denied', employeeId, targetFloor };
    }
    const agent = coordinator.employees.get(employeeId);
    const fromFloor = floorByEmployee.get(employeeId);
    const destInfo = CANONICAL_FLOOR_ELEVATIONS[targetFloor];

    floorByEmployee.set(employeeId, targetFloor);
    agent.position.y = destInfo.y;
    agent.zone = destInfo.name;

    // Update living production system employee floor mirror safely
    const livingEmp = nexus.living.selectEmployee(employeeId);
    const event = {
      employeeId,
      name: livingEmp?.name || agent.displayName,
      fromFloor,
      toFloor: targetFloor,
      elevationY: destInfo.y,
      destinationZone: destInfo.name,
      unrestrictedOverride: employeeId === 'emp_ryan',
    };
    floorTransitions.push(event);
    return { ok: true, ...event };
  }

  function assignAndAnimateWorkstation(employeeId, workstationId, task = null) {
    const ws = nexus.getWorkstation(workstationId);
    if (!ws) return { ok: false, reason: 'unknown_workstation', workstationId };

    // Move employee to workstation's canonical floor first
    const nav = moveEmployeeToFloor(employeeId, ws.floor);
    if (!nav.ok) return nav;

    // Assign in Vesper's ActivityWorkstationUI / LivingProductionSystem
    const uiRes = activityUI
      ? activityUI.assignToWorkstation(employeeId, workstationId, task)
      : nexus.living.assignTask(employeeId, { task: task || `work:${workstationId}`, from: 'convergence_014' });
    if (!uiRes.ok) return uiRes;

    // Reserve workstation & animate in Noctis's HQFloorCoordinator
    const reserved = coordinator.assignWorkstation(employeeId, workstationId);
    const agent = coordinator.employees.get(employeeId);
    agent.position.y = CANONICAL_FLOOR_ELEVATIONS[ws.floor].y;

    const record = {
      employeeId,
      workstationId,
      department: ws.department,
      floor: ws.floor,
      task: task || `work:${workstationId}`,
      reserved,
      animationState: agent.state,
      activeClip: agent.activeClip,
    };
    workstationEvents.push(record);
    return { ok: true, ...record };
  }

  /** Play Ryan gesture by either Noctis semantic name OR CV009/Vesper clip ID */
  function playRyanGesture(semanticOrClipId) {
    let clipId = semanticOrClipId;
    if (RYAN_GESTURE_BRIDGE[semanticOrClipId]) {
      clipId = RYAN_GESTURE_BRIDGE[semanticOrClipId].clipId;
    }
    const res = gestureController.play(clipId);
    if (!res.ok) return res;

    const ryanAgent = coordinator.employees.get('emp_ryan');
    ryanAgent.activeClip = clipId;
    gestureEvents.push({
      requested: semanticOrClipId,
      resolvedClipId: clipId,
      duration_s: res.duration_s,
      reducedMotion: res.reducedMotion,
    });
    return { ...res, resolvedClipId: clipId };
  }

  /** Attempt Ryan appearance certification — fails closed without blocking studio */
  function attemptRyanAppearanceCertification(assetMeta) {
    const check = validateRyanAppearanceIdentity(assetMeta);
    if (!check.allowed) {
      ryanAppearanceStatus = check;
    }
    return {
      ...check,
      studioOperational: true,
      activeEmployeesCount: coordinator.employees.size,
      activeFloorsCount: Object.keys(CANONICAL_FLOOR_ELEVATIONS).length,
      activeWorkstationsCount: nexus.listWorkstations().length,
    };
  }

  /** Start verified 60 FPS real-WAV lip-sync playback on Ryan */
  function startRyanMasterLipSync(voiceRequest = null) {
    const voiceCheck = validateRyanVoiceLock(
      voiceRequest || {
        voiceId: RYAN_VOICE_LOCK_POLICY.voiceId,
        speed: 1.0,
        pitchSemitones: 0.0,
        masterWavSha256: assets.ryanLipSyncTrack.source_audio.sha256,
        providerAvailable: true,
      }
    );
    if (!voiceCheck.allowed) {
      lipSyncActive = false;
      return { ok: false, voiceCheck, mode: voiceCheck.mode };
    }
    lipSyncActive = true;
    lipSyncFrameCursor = 0;
    const ryanAgent = coordinator.employees.get('emp_ryan');
    ryanAgent.transitionTo(EMPLOYEE_STATES.SPEAKING_DIALOGUE, { expression: 'warm_smile' });
    return {
      ok: true,
      voiceCheck,
      totalFrames: assets.ryanLipSyncTrack.total_frames,
      durationSeconds: assets.ryanLipSyncTrack.source_audio.duration_seconds,
    };
  }

  /** Advance combined simulation by dt seconds (supports exact 1/60s frames) */
  function step(dt = 1 / 60) {
    gestureController.update(dt);
    const snapshots = coordinator.tick(dt);

    if (lipSyncActive && lipSyncFrameCursor < assets.ryanLipSyncTrack.keyframes.length) {
      const kf = assets.ryanLipSyncTrack.keyframes[lipSyncFrameCursor];
      const ryanSnap = snapshots.emp_ryan;
      const ryanAgent = coordinator.employees.get('emp_ryan');

      for (const v of VISEMES_OCULUS_15) ryanSnap.morphWeights[v] = 0;
      ryanSnap.morphWeights[kf.v] = kf.w;
      ryanSnap.morphWeights.jawOpen = Math.max(ryanSnap.morphWeights.jawOpen, kf.jaw);
      ryanSnap.morphWeights.browInnerUp = Math.min(1, ryanSnap.morphWeights.browInnerUp + kf.brow);

      ryanAgent.facial.weights = { ...ryanSnap.morphWeights };
      if (ryanCharacter?.applyLipSyncFrame) {
        ryanCharacter.applyLipSyncFrame(ryanSnap.morphWeights);
      }

      lastLipSyncFrame = { ...kf };
      lipSyncFrameCursor++;
      if (lipSyncFrameCursor >= assets.ryanLipSyncTrack.keyframes.length) {
        lipSyncActive = false;
      }
    }

    return {
      snapshots,
      lipSyncActive,
      lipSyncFrameIndex: lipSyncFrameCursor,
      lastLipSyncFrame,
      gestureState: gestureController.getState(),
    };
  }

  return {
    assets,
    coordinator,
    gestureController,
    canEmployeeNavigate,
    moveEmployeeToFloor,
    assignAndAnimateWorkstation,
    playRyanGesture,
    attemptRyanAppearanceCertification,
    startRyanMasterLipSync,
    step,
    getFloor: (id) => floorByEmployee.get(id),
    getGovernanceSummary: () => ({
      ryanAppearanceStatus,
      ryanVoiceProfile: RYAN_VOICE_LOCK_POLICY.voiceProfileId,
      ryanVoiceMasterSha256: RYAN_VOICE_LOCK_POLICY.masterWavSha256,
      ryanUnrestrictedFloors: true,
      studioOperational: true,
      canonicalFloors: 7,
      canonicalDepartments: 24,
      approvedEmployees: coordinator.employees.size,
      canonicalExpressions: Object.keys(RYAN_CANONICAL_EXPRESSIONS).length,
      canonicalGestures: Object.keys(RYAN_GESTURE_CATALOG).length,
      morphTargetStandard: `${ARKIT_52.length} ARKit + ${VISEMES_OCULUS_15.length} Oculus = ${ALL_MORPH_KEYS.length}`,
    }),
    getTelemetry: () => ({
      floorTransitions,
      gestureEvents,
      workstationEvents,
      lipSyncFramesPlayed: lipSyncFrameCursor,
    }),
  };
}
