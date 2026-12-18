/**
 * OPERATION CONVERGENCE 014 — Combined Staging Integration Test Suite
 * Tests canonical 7-level HQ preservation, 24 departments, 10 approved employees,
 * actual character movement, workstation interactions, gesture playback,
 * real 60 FPS lip synchronization, Ryan unrestricted floor transitions, and
 * non-blocking fail-closed Ryan appearance governance.
 */

import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { createNeuralNexus } from '../src/neuralNexus.js';
import { createActivityWorkstationUI } from '../src/activityWorkstationUI.js';
import { createConvergenceRuntime } from '../src/convergenceIntegration.js';
import { RYAN_GESTURE_CATALOG } from '../src/ryanGesturePolish.js';
import { ALL_MORPH_KEYS } from '../src/noctis/crush3d_facial_animation_engine.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const TELEMETRY_OUT = path.resolve(__dirname, '../convergence_014_telemetry.json');

describe('CONVERGENCE 014 — Combined Vesper + Noctis Staging Integration', () => {
  it('preserves canonical 7-level HQ, 24 departments/workstations, and all 10 approved employees', () => {
    const nexus = createNeuralNexus();
    const ui = createActivityWorkstationUI(nexus);
    const rt = createConvergenceRuntime({ nexus, activityUI: ui });
    const gov = rt.getGovernanceSummary();

    assert.equal(gov.canonicalFloors, 7);
    assert.equal(gov.canonicalDepartments, 24);
    assert.equal(nexus.listWorkstations().length, 24);
    assert.equal(gov.approvedEmployees, 10);
    assert.equal(gov.canonicalExpressions, 6);
    assert.equal(gov.canonicalGestures, 6);
    assert.equal(gov.studioOperational, true);
  });

  it('verifies actual character movement and Ryan unrestricted floor transitions across all 7 levels (0-6)', () => {
    const nexus = createNeuralNexus();
    const ui = createActivityWorkstationUI(nexus);
    const rt = createConvergenceRuntime({ nexus, activityUI: ui });

    // Walk Ryan across all 7 floors: 0 -> 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 2
    const tour = [1, 2, 3, 4, 5, 6, 2];
    for (const fl of tour) {
      assert.equal(rt.canEmployeeNavigate('emp_ryan', fl), true);
      const mv = rt.moveEmployeeToFloor('emp_ryan', fl);
      assert.equal(mv.ok, true);
      assert.equal(mv.elevationY, fl * 8);
      assert.equal(rt.getFloor('emp_ryan'), fl);
    }

    // Actual horizontal walking movement on Floor 2
    const ryanAgent = rt.coordinator.employees.get('emp_ryan');
    ryanAgent.walkTo({ x: 3.0, z: 1.5 });
    for (let i = 0; i < 120; i++) rt.step(0.05);
    assert.ok(Math.hypot(ryanAgent.position.x - 3.0, ryanAgent.position.z - 1.5) < 0.1);
  });

  it('verifies live workstation interactions synchronized across Vesper UI and Noctis employee controller', () => {
    const nexus = createNeuralNexus();
    const ui = createActivityWorkstationUI(nexus);
    const rt = createConvergenceRuntime({ nexus, activityUI: ui });
    const stations = nexus.listWorkstations();

    const wsAnim = stations.find((w) => w.department === 'Animation & Character Production');
    const wsGame = stations.find((w) => w.department === 'Gaming & Immersive Experiences');
    const wsCmd = stations.find((w) => w.department === 'Central Command & Production');

    const r1 = rt.assignAndAnimateWorkstation('emp_noc', wsAnim.id, 'verify_facial_rig');
    const r2 = rt.assignAndAnimateWorkstation('emp_vesper', wsGame.id, 'stage_floor3_mystery');
    const r3 = rt.assignAndAnimateWorkstation('emp_jinx', wsCmd.id, 'convergence_gate_review');

    assert.equal(r1.ok, true);
    assert.equal(r2.ok, true);
    assert.equal(r3.ok, true);
    assert.equal(r1.animationState, 'WORKSTATION_ACTIVE');
    assert.equal(nexus.living.selectEmployee('emp_noc').state, 'assigned');
    assert.equal(ui.snapshot().workstations.length, 24);
  });

  it('verifies gesture playback for both Noctis semantic names and Vesper RYAN_GESTURE_CATALOG clip IDs', () => {
    const nexus = createNeuralNexus();
    const rt = createConvergenceRuntime({ nexus });

    // Semantic names
    assert.equal(rt.playRyanGesture('open_hand_welcome').resolvedClipId, 'RYAN_GEST_WELCOME_01');
    assert.equal(rt.playRyanGesture('camera_frame_hands').resolvedClipId, 'RYAN_GEST_FRAME_01');
    assert.equal(rt.playRyanGesture('studio_point_mark').resolvedClipId, 'RYAN_GEST_MARK_01');

    // Direct clip IDs from Vesper's catalog
    for (const clipId of Object.keys(RYAN_GESTURE_CATALOG)) {
      const res = rt.playRyanGesture(clipId);
      assert.equal(res.ok, true);
      rt.step(0.1);
    }

    // Verify all 6 clips exist in the bundled optimized binary GLB
    const glbBuf = fs.readFileSync(rt.assets.standinGlbPath);
    const gltf = JSON.parse(glbBuf.subarray(20, 20 + glbBuf.readUInt32LE(12)).toString('utf8'));
    const glbClips = new Set(gltf.animations.map((a) => a.name));
    for (const clipId of Object.keys(RYAN_GESTURE_CATALOG)) {
      assert.ok(glbClips.has(clipId), `Missing clip ${clipId} in bundled STANDIN_NOT_RYAN_BROWSER_OPT.glb`);
    }
  });

  it('runs full 1,124-frame 60 FPS lip synchronization, enforces non-blocking Ryan appearance block, and exports telemetry', () => {
    const nexus = createNeuralNexus();
    const ui = createActivityWorkstationUI(nexus);
    const rt = createConvergenceRuntime({ nexus, activityUI: ui });

    // Non-blocking Ryan appearance block check
    const blockAttempt = rt.attemptRyanAppearanceCertification({
      filename: 'STANDIN_NOT_RYAN_BROWSER_OPT.glb',
      approvedForProduction: true,
    });
    assert.equal(blockAttempt.allowed, false);
    assert.equal(blockAttempt.status, 'BLOCKED_APPEARANCE_APPROVAL_REQUIRED');
    assert.equal(blockAttempt.studioOperational, true, 'Studio must remain operational while Ryan appearance is blocked');

    // Run Ryan tour + workstation assignments + gestures + full 1,124-frame 60 FPS lip-sync
    [0, 1, 2, 3, 4, 5, 6, 2].forEach((fl) => rt.moveEmployeeToFloor('emp_ryan', fl));
    const stations = nexus.listWorkstations();
    rt.assignAndAnimateWorkstation('emp_cat', stations[0].id, 'lobby_ops_monitor');
    rt.assignAndAnimateWorkstation('emp_perplex', stations[3].id, 'vault_catalog_check');
    rt.assignAndAnimateWorkstation('emp_noc', stations[6].id, 'facial_rig_qa');
    rt.assignAndAnimateWorkstation('emp_vesper', stations[9].id, 'detective_floor3_test');
    rt.assignAndAnimateWorkstation('emp_orion', stations[12].id, 'backend_contract_audit');
    rt.assignAndAnimateWorkstation('emp_jinx', stations[15].id, 'convergence_014_dispatch');

    ['open_hand_welcome', 'listening_head_tilt', 'rehearsal_cue_nod', 'studio_point_mark', 'camera_frame_hands', 'idle_breathing']
      .forEach((g) => rt.playRyanGesture(g));

    const ls = rt.startRyanMasterLipSync();
    assert.equal(ls.ok, true);
    assert.equal(ls.totalFrames, 1124);

    const lipSyncSamples = [];
    let morphChecks = 0;
    for (let f = 0; f < ls.totalFrames; f++) {
      const tick = rt.step(1 / 60);
      const w = tick.snapshots.emp_ryan.morphWeights;
      for (const k of ALL_MORPH_KEYS) {
        assert.ok(Number.isFinite(w[k]) && w[k] >= 0 && w[k] <= 1);
        morphChecks++;
      }
      if (f % 4 === 0) {
        lipSyncSamples.push({
          t: tick.lastLipSyncFrame.t,
          v: tick.lastLipSyncFrame.v,
          rms: tick.lastLipSyncFrame.rms,
          jaw: Number(w.jawOpen.toFixed(4)),
          smile: Number(w.mouthSmileLeft.toFixed(4)),
          blink: Number(w.eyeBlinkLeft.toFixed(4)),
        });
      }
    }

    assert.equal(morphChecks, 1124 * 67);

    // Export real telemetry for visual demonstration rendering
    const telemetryPayload = {
      operation: 'OPERATION-CONVERGENCE-014',
      generated_utc: new Date().toISOString(),
      governance: rt.getGovernanceSummary(),
      ryanAppearanceBlockCheck: blockAttempt,
      telemetry: rt.getTelemetry(),
      lipSyncSamples,
      morphChecksVerified: morphChecks,
    };
    fs.writeFileSync(TELEMETRY_OUT, JSON.stringify(telemetryPayload, null, 2), 'utf8');
  });
});
