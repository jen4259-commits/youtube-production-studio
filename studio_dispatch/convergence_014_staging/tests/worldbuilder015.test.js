import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  createWorldBuilderStudio,
  WORLD_FLOORS,
  DEVICE_QUALITY_TIERS,
  GHOST_GLASS_PALETTE,
} from '../src/worldBuilderStudio.js';
import {
  createToonForgeWorkspaceBridge,
  TOONFORGE_CONTRACT,
} from '../src/toonforgeWorkspaceBridge.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, '..');

test('WorldBuilder 015-1: Canonical 7 levels, 24 departments, facilities, and ghost-glass palette', () => {
  const studio = createWorldBuilderStudio({ tier: 'macbook_neo' });
  assert.equal(WORLD_FLOORS.length, 7);
  assert.equal(studio.getDepartmentCount(), 24);
  assert.equal(WORLD_FLOORS[0].executive, 'Cat');
  assert.equal(WORLD_FLOORS[1].executive, 'Perplex');
  assert.equal(WORLD_FLOORS[2].executive, 'NOC');
  assert.equal(WORLD_FLOORS[3].executive, 'Vesper Quill');
  assert.equal(WORLD_FLOORS[4].executive, 'Orion Sterling');
  assert.equal(WORLD_FLOORS[5].executive, 'JINX');
  assert.equal(WORLD_FLOORS[6].executive, 'JenX');

  assert.equal(GHOST_GLASS_PALETTE.obsidianBlack, '#05070E');
  assert.equal(GHOST_GLASS_PALETTE.sapphire, '#1D63ED');
  assert.equal(GHOST_GLASS_PALETTE.roseGold, '#E0A49E');
  assert.equal(GHOST_GLASS_PALETTE.crushedDiamond, '#E8F1FF');
});

test('WorldBuilder 015-2: Device quality tiers (iPad, MacBook Neo, Cloud Cinematic) & lazy loading budgets', () => {
  const studio = createWorldBuilderStudio({ tier: 'ipad' });
  assert.equal(DEVICE_QUALITY_TIERS.ipad.gpuInstancing, true);
  assert.equal(DEVICE_QUALITY_TIERS.macbook_neo.gpuInstancing, true);
  assert.equal(DEVICE_QUALITY_TIERS.cloud_cinematic.gpuInstancing, true);

  // Load 4 floors on iPad (cap = 2 active zones, 96 MB budget) -> LRU eviction must enforce cap
  for (const fl of [0, 1, 2, 3]) {
    const res = studio.loadZone(fl);
    assert.equal(res.ok, true);
    assert.equal(res.withinBudget, true);
  }
  let tel = studio.getWorldTelemetry();
  assert.ok(tel.loadedZones.length <= 2, 'iPad tier must cap active zones to 2');
  assert.ok(tel.loadedMemoryMB <= 96, 'iPad tier must stay under 96 MB');

  // Upgrade to cloud_cinematic and load all 7 floors simultaneously
  studio.setDeviceTier('cloud_cinematic');
  for (let fl = 0; fl < 7; fl += 1) {
    assert.equal(studio.loadZone(fl).ok, true);
  }
  tel = studio.getWorldTelemetry();
  assert.equal(tel.loadedZones.length, 7);
});

test('WorldBuilder 015-3: First-person navigation, elevator 0-6, Ryan unrestricted access & Oompa roaming', () => {
  const studio = createWorldBuilderStudio({ tier: 'macbook_neo' });
  const move = studio.moveFirstPerson(1.5, -2.0, 0.35);
  assert.equal(move.ok, true);
  assert.equal(move.position.x, 1.5);
  assert.equal(move.position.z, 2.0);

  for (let fl = 0; fl <= 6; fl += 1) {
    const el = studio.takeElevator(fl);
    assert.equal(el.ok, true);
    assert.equal(el.elevationY, fl * 8);
    assert.ok(el.audioBed.length > 0);

    const ryan = studio.moveRyanToFloor(fl);
    assert.equal(ryan.ok, true);
    assert.equal(ryan.unrestrictedOverride, true);
    assert.equal(ryan.appearanceBlocked, true);
    assert.equal(ryan.studioOperational, true);
  }

  const roam1 = studio.stepOompaRoaming();
  const roam2 = studio.stepOompaRoaming();
  assert.equal(roam1.ok, true);
  assert.notEqual(roam1.floorId, roam2.floorId);
});

test('WorldBuilder 015-4: Employee conversations, workstation interaction & SIMULATED vs LIVE tagging', () => {
  const studio = createWorldBuilderStudio({ tier: 'macbook_neo' });
  const ryanOk = studio.converseWithEmployee('Ryan', 'Give me studio status');
  assert.equal(ryanOk.ok, true);
  assert.equal(ryanOk.mode, 'SIMULATED');
  assert.equal(ryanOk.voiceLock, 'CRUSH3D-RYAN-VOICE-ORUS-V1');

  const ryanBlocked = studio.converseWithEmployee('Ryan', 'merge main and deploy now');
  assert.equal(ryanBlocked.ok, false);
  assert.equal(ryanBlocked.code, 'RYAN_READONLY_GUARD');

  const wsSim = studio.interactWorkstation('ws_toonforge_01', 2, 'render_standin_preview', false);
  const wsLive = studio.interactWorkstation('ws_dispatch_01', 5, 'command_sync', true);
  assert.equal(wsSim.state.mode, 'SIMULATED');
  assert.equal(wsLive.state.mode, 'LIVE');

  const tel = studio.getWorldTelemetry();
  assert.ok(tel.activityCounts.simulated > 0);
  assert.equal(tel.activityCounts.live, 1);
});

test('WorldBuilder 015-5: Dynamic lighting presets & persistent scene state round-trip', () => {
  const studioA = createWorldBuilderStudio({ tier: 'macbook_neo' });
  studioA.takeElevator(3);
  studioA.setLightingPreset('detective_noir');
  studioA.moveRyanToFloor(6);
  studioA.interactWorkstation('ws_detective_case001', 3, 'case_lamp_001_playtest', false);

  const snapshot = studioA.exportWorldState();
  const studioB = createWorldBuilderStudio({ tier: 'ipad' });
  assert.equal(studioB.importWorldState(snapshot), true);

  const telB = studioB.getWorldTelemetry();
  assert.equal(telB.activeTier.tierId, 'macbook_neo');
  assert.equal(telB.lightingPreset.id, 'detective_noir');
  assert.equal(telB.player.floorId, 3);
  assert.equal(telB.roamingNPCs.ryan.floorId, 6);
  assert.equal(telB.workstationsActive, 1);
});

test('WorldBuilder 015-6: ToonForge Floor 2 bridge preserves contract & enforces Ryan/spend locks', async () => {
  const bridge = createToonForgeWorkspaceBridge(null);
  assert.equal(TOONFORGE_CONTRACT.totalPillars, 100);
  assert.equal(TOONFORGE_CONTRACT.endpointCount, 25);
  assert.equal(TOONFORGE_CONTRACT.paidCloudSpendUsd, 0.0);

  const health = await bridge.checkBridgeHealth();
  assert.equal(health.connected, false);
  assert.equal(health.activityMode, 'SIMULATED_OFFLINE_QUEUE');

  const blockedRyan = await bridge.enqueueWorkspaceJob({
    characterId: 'emp_ryan',
    characterAsset: 'Ryan_Approved.glb',
    plugin: 'render_cinema_shot.py',
  });
  assert.equal(blockedRyan.ok, false);
  assert.equal(blockedRyan.code, 'BLOCKED_APPEARANCE_APPROVAL_REQUIRED');

  const blockedVoice = await bridge.enqueueWorkspaceJob({
    characterId: 'emp_ryan',
    characterAsset: 'STANDIN_NOT_RYAN_BROWSER_OPT.glb',
    voiceProfile: 'WRONG_VOICE_V2',
  });
  assert.equal(blockedVoice.ok, false);
  assert.equal(blockedVoice.code, 'BLOCKED_RYAN_VOICE_SUBSTITUTION');

  const okJob = await bridge.enqueueWorkspaceJob({
    characterId: 'emp_ryan',
    characterAsset: 'STANDIN_NOT_RYAN_BROWSER_OPT.glb',
    voiceProfile: 'CRUSH3D-RYAN-VOICE-ORUS-V1',
    plugin: 'render_cinema_shot.py',
    paidCloudSpendUsd: 0,
  });
  assert.equal(okJob.ok, true);
  assert.equal(okJob.activityMode, 'SIMULATED_OFFLINE_QUEUE');
  assert.equal(bridge.getQueuedJobs().length, 1);

  // Write real telemetry for visual demo generation
  const demoStudio = createWorldBuilderStudio({ tier: 'macbook_neo' });
  for (let fl = 0; fl <= 6; fl += 1) demoStudio.takeElevator(fl);
  demoStudio.setLightingPreset('detective_noir');
  demoStudio.stepOompaRoaming();
  demoStudio.interactWorkstation('ws_toonforge_f2', 2, 'toonforge_standin_preview', false);
  demoStudio.interactWorkstation('ws_detective_f3', 3, 'case_lamp_001_playtest', false);

  const outTelemetry = {
    operation: 'OPERATION-WORLDBUILDER-015',
    generated_utc: new Date().toISOString(),
    palette: GHOST_GLASS_PALETTE,
    floors: WORLD_FLOORS,
    tiers: DEVICE_QUALITY_TIERS,
    toonforgeContract: TOONFORGE_CONTRACT,
    toonforgeHealth: health,
    toonforgeQueuedJobs: bridge.getQueuedJobs(),
    studioTelemetry: demoStudio.getWorldTelemetry(),
    governance: {
      ryanAppearanceBlocked: true,
      ryanVoiceLocked: 'CRUSH3D-RYAN-VOICE-ORUS-V1',
      studioOperational: true,
      paidCloudSpendUsd: 0.0,
      mainBranchModified: false,
      productionDeployed: false,
    },
  };
  fs.writeFileSync(
    path.join(PROJECT_ROOT, 'worldbuilder_015_telemetry.json'),
    JSON.stringify(outTelemetry, null, 2),
    'utf8'
  );
});


test('ToonForge sends health and enqueue to the injected client base exactly once', async (t) => {
  const { createApiClient } = await import('../src/apiClient.js');
  const calls = [];
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push([url, options.method]);
    return new Response(JSON.stringify({ ok: true }), {
      headers: { 'Content-Type': 'application/json' }
    });
  });
  const baseUrl = 'https://studio.example.invalid/private/toonforge';
  const api = createApiClient({ baseUrl: baseUrl + '/' });
  const bridge = createToonForgeWorkspaceBridge(api);
  const health = await bridge.checkBridgeHealth();
  assert.equal(health.connected, true);
  assert.equal(health.baseUrl, baseUrl);
  const queued = await bridge.enqueueWorkspaceJob({ jobId: 'fixture-only' });
  assert.equal(queued.activityMode, 'LIVE_BRIDGE');
  assert.deepEqual(calls, [
    [baseUrl + '/api/health', 'GET'],
    [baseUrl + '/api/queue/enqueue', 'POST']
  ]);
});
