/**
 * CrUsH-3D Operation WorldBuilder 015 — Modular 7-Level Immersive Studio
 * Branch: feature/noctis-worldbuilder-015
 *
 * Continues Convergence 014 & First Contact without restarting completed work.
 * Preserves canonical 7 levels (G/0 through 06), 24 departments, approved
 * employee identities, Ryan unrestricted floor access, Oompa Loompa roaming,
 * and Black / Crushed-Diamond / Sapphire / Rose-Gold Ghost-Glass aesthetic.
 */

export const GHOST_GLASS_PALETTE = Object.freeze({
  obsidianBlack: '#05070E',
  deepVoid: '#0B1020',
  crushedDiamond: '#E8F1FF',
  sapphire: '#1D63ED',
  sapphireGlow: '#5BA4FF',
  roseGold: '#E0A49E',
  roseGoldHighlight: '#F5C7C0',
  glassOpacity: 0.42,
  glassIor: 1.48,
});

export const DEVICE_QUALITY_TIERS = Object.freeze({
  ipad: {
    tierId: 'ipad',
    label: 'iPad (Mobile Touch)',
    maxMemoryMB: 96,
    maxActiveZones: 2,
    gpuInstancing: true,
    maxInstancesPerBatch: 128,
    shadowMapSize: 1024,
    textureMaxRes: 1024,
    targetFps: 60,
    postProcessing: 'light_bloom',
  },
  macbook_neo: {
    tierId: 'macbook_neo',
    label: 'MacBook Neo (Apple Silicon Local)',
    maxMemoryMB: 128,
    maxActiveZones: 4,
    gpuInstancing: true,
    maxInstancesPerBatch: 512,
    shadowMapSize: 2048,
    textureMaxRes: 2048,
    targetFps: 60,
    postProcessing: 'ghost_glass_ssr',
  },
  cloud_cinematic: {
    tierId: 'cloud_cinematic',
    label: 'Cloud Cinematic Production (Colab T4 / GPU)',
    maxMemoryMB: 1024,
    maxActiveZones: 7,
    gpuInstancing: true,
    maxInstancesPerBatch: 4096,
    shadowMapSize: 4096,
    textureMaxRes: 4096,
    targetFps: 60,
    postProcessing: 'cinematic_aces_path_preview',
  },
});

export const LIGHTING_PRESETS = Object.freeze({
  studio_day: { id: 'studio_day', keyIntensity: 1.25, sapphireRim: 0.7, roseGoldFill: 0.55, ambient: 0.35 },
  soundstage_record: { id: 'soundstage_record', keyIntensity: 1.6, sapphireRim: 0.9, roseGoldFill: 0.3, ambient: 0.15 },
  screening_dark: { id: 'screening_dark', keyIntensity: 0.2, sapphireRim: 0.45, roseGoldFill: 0.25, ambient: 0.08 },
  detective_noir: { id: 'detective_noir', keyIntensity: 0.85, sapphireRim: 1.1, roseGoldFill: 0.4, ambient: 0.12 },
});

export const WORLD_FLOORS = Object.freeze([
  {
    floorId: 0,
    code: 'G',
    elevationY: 0,
    zoneId: 'zone_f0_operations',
    name: 'Lobby & Studio Operations',
    executive: 'Cat',
    facilities: ['Ghost-Glass Atrium', 'Screening Theater A', 'Concierge & Ops Wall', 'Oompa Loompa Roaming Promenade'],
    audioBed: 'atrium_chime_warm_reverb',
    estimatedMemoryMB: 18.5,
    instancedPropCount: 96,
    departments: ['Lobby & Studio Operations', 'Visitor Concierge', 'Screening & Premiere Ops', 'Facilities & Safety'],
  },
  {
    floorId: 1,
    code: '01',
    elevationY: 8,
    zoneId: 'zone_f1_assets',
    name: 'Research & Asset Intelligence',
    executive: 'Perplex',
    facilities: ['Interactive Asset Library', 'License & HOLD Isolation Vault', 'True-Crime Research Archive'],
    audioBed: 'library_soft_hum',
    estimatedMemoryMB: 16.0,
    instancedPropCount: 112,
    departments: ['Research & Asset Intelligence', 'Asset Library & Catalog', 'Licensing & Compliance Audit', 'True-Crime Case Research'],
  },
  {
    floorId: 2,
    code: '02',
    elevationY: 16,
    zoneId: 'zone_f2_animation',
    name: 'Animation & Character Production',
    executive: 'NOC',
    facilities: ['ToonForge Animation Workspace', 'Soundstage 0 (Breathing Lamp)', 'Voice Recording Booth A (Orus Lock)', 'Editing & Mastering Suites 1-2'],
    audioBed: 'soundstage_treated_deadroom',
    estimatedMemoryMB: 24.5,
    instancedPropCount: 144,
    departments: ['Animation & Character Production', 'ToonForge Pipeline', 'Voice & Lip-Sync Booth', 'Editorial & Mastering'],
  },
  {
    floorId: 3,
    code: '03',
    elevationY: 24,
    zoneId: 'zone_f3_gaming',
    name: 'Gaming & Immersive Experiences',
    executive: 'Vesper Quill',
    facilities: ['Detective Game Playtest Arena (Case 001)', 'Interactive Level Sandbox', 'Playtest & QA Pods'],
    audioBed: 'noir_synth_ambient',
    estimatedMemoryMB: 21.0,
    instancedPropCount: 128,
    departments: ['Gaming & Immersive Experiences', 'Detective Mystery Dev', 'Level Design & Shaders', 'Playtest & QA'],
  },
  {
    floorId: 4,
    code: '04',
    elevationY: 32,
    zoneId: 'zone_f4_engineering',
    name: 'Engineering & Infrastructure',
    executive: 'Orion Sterling',
    facilities: ['Dispatch Backend Control', 'Persistence & Telemetry Core', 'Security & Sandbox Lab'],
    audioBed: 'server_rack_sapphire_hum',
    estimatedMemoryMB: 15.5,
    instancedPropCount: 104,
    departments: ['Engineering & Infrastructure', 'Backend & Dispatch API', 'Security & Governance', 'Cloud Burst & Telemetry'],
  },
  {
    floorId: 5,
    code: '05',
    elevationY: 40,
    zoneId: 'zone_f5_command',
    name: 'Central Command & Production',
    executive: 'JINX',
    facilities: ['Holographic Dispatch War Room', 'Validation & Handover Console', 'Cross-Department Comms Bridge'],
    audioBed: 'command_deck_subtle_pulse',
    estimatedMemoryMB: 14.0,
    instancedPropCount: 84,
    departments: ['Central Command & Production', 'Shift Handover & Dispatch', 'Validation & QA Sign-off'],
  },
  {
    floorId: 6,
    code: '06',
    elevationY: 48,
    zoneId: 'zone_f6_executive',
    name: 'Executive Penthouse',
    executive: 'JenX',
    facilities: ['Executive Screening Lounge', 'Founder Governance Console', 'Crushed-Diamond Sky Observatory'],
    audioBed: 'penthouse_sky_glass_calm',
    estimatedMemoryMB: 13.5,
    instancedPropCount: 64,
    departments: ['Executive Penthouse'],
  },
]);

export function createWorldBuilderStudio(options = {}) {
  const tierKey = options.tier && DEVICE_QUALITY_TIERS[options.tier] ? options.tier : 'macbook_neo';
  let activeTier = DEVICE_QUALITY_TIERS[tierKey];
  let lightingPreset = LIGHTING_PRESETS.studio_day;

  const loadedZones = new Map(); // zoneId -> floor meta
  const workstationStates = new Map();
  const activityLog = [];

  const player = {
    mode: 'first_person',
    floorId: 0,
    position: { x: 0, y: 0, z: 4 },
    yawRad: 0,
    pitchRad: 0,
  };

  const roamingNPCs = {
    ryan: {
      id: 'emp_ryan',
      name: 'Ryan',
      floorId: 0,
      unrestrictedFloors: true,
      voiceLock: 'CRUSH3D-RYAN-VOICE-ORUS-V1',
      appearanceStatus: 'BLOCKED_APPEARANCE_APPROVAL_REQUIRED',
      standInActive: true,
    },
    oompaLoompa: {
      id: 'emp_oompa',
      name: 'Oompa Loompa',
      floorId: 0,
      roamingEnabled: true,
      patrolIndex: 0,
      patrolRoute: [0, 1, 2, 3, 0],
    },
  };

  function logActivity(kind, detail, mode = 'SIMULATED') {
    const entry = {
      id: `act_${activityLog.length + 1}`,
      kind,
      mode, // strictly 'SIMULATED' or 'LIVE'
      detail,
      ts: new Date().toISOString(),
    };
    activityLog.push(entry);
    return entry;
  }

  function getFloor(floorId) {
    return WORLD_FLOORS.find((f) => f.floorId === floorId) || null;
  }

  function getLoadedMemoryMB() {
    let total = 0;
    for (const z of loadedZones.values()) total += z.estimatedMemoryMB;
    return Number(total.toFixed(2));
  }

  function loadZone(floorId, mode = 'SIMULATED') {
    const floor = getFloor(floorId);
    if (!floor) return { ok: false, code: 'INVALID_FLOOR' };
    if (loadedZones.has(floor.zoneId)) {
      return { ok: true, cached: true, zoneId: floor.zoneId, audioBed: floor.audioBed, memoryMB: getLoadedMemoryMB(), withinBudget: getLoadedMemoryMB() <= activeTier.maxMemoryMB };
    }

    // Lazy eviction (LRU) if active zone cap or memory budget would be exceeded
    while (
      loadedZones.size >= activeTier.maxActiveZones ||
      getLoadedMemoryMB() + floor.estimatedMemoryMB > activeTier.maxMemoryMB
    ) {
      const oldestKey = loadedZones.keys().next().value;
      if (!oldestKey) break;
      loadedZones.delete(oldestKey);
    }

    loadedZones.set(floor.zoneId, floor);
    logActivity('zone_loaded', { zoneId: floor.zoneId, floorId, tier: activeTier.tierId }, mode);
    return {
      ok: true,
      cached: false,
      zoneId: floor.zoneId,
      audioBed: floor.audioBed,
      memoryMB: getLoadedMemoryMB(),
      withinBudget: getLoadedMemoryMB() <= activeTier.maxMemoryMB,
    };
  }

  function unloadZone(floorId) {
    const floor = getFloor(floorId);
    if (!floor) return { ok: false };
    const removed = loadedZones.delete(floor.zoneId);
    return { ok: removed, zoneId: floor.zoneId, memoryMB: getLoadedMemoryMB() };
  }

  function setDeviceTier(newTierId) {
    const next = DEVICE_QUALITY_TIERS[newTierId];
    if (!next) return { ok: false, code: 'UNKNOWN_TIER' };
    activeTier = next;
    while (loadedZones.size > activeTier.maxActiveZones || getLoadedMemoryMB() > activeTier.maxMemoryMB) {
      const oldestKey = loadedZones.keys().next().value;
      if (!oldestKey) break;
      loadedZones.delete(oldestKey);
    }
    logActivity('tier_changed', { tierId: activeTier.tierId, maxMemoryMB: activeTier.maxMemoryMB }, 'SIMULATED');
    return { ok: true, tier: activeTier, memoryMB: getLoadedMemoryMB() };
  }

  function setLightingPreset(presetId) {
    const p = LIGHTING_PRESETS[presetId];
    if (!p) return { ok: false, code: 'UNKNOWN_LIGHTING_PRESET' };
    lightingPreset = p;
    logActivity('lighting_changed', { presetId: p.id }, 'SIMULATED');
    return { ok: true, lighting: lightingPreset };
  }

  function moveFirstPerson(dx, dz, yawDelta = 0) {
    player.position.x = Number((player.position.x + dx).toFixed(3));
    player.position.z = Number((player.position.z + dz).toFixed(3));
    player.yawRad = Number((player.yawRad + yawDelta).toFixed(4));
    return { ok: true, position: { ...player.position }, yawRad: player.yawRad };
  }

  function takeElevator(targetFloorId) {
    const floor = getFloor(targetFloorId);
    if (!floor) return { ok: false, code: 'INVALID_FLOOR' };
    const loadRes = loadZone(targetFloorId, 'SIMULATED');
    player.floorId = targetFloorId;
    player.position.y = floor.elevationY;
    logActivity('elevator_transition', { toFloor: targetFloorId, elevationY: floor.elevationY, audioBed: floor.audioBed }, 'SIMULATED');
    return {
      ok: true,
      floorId: targetFloorId,
      code: floor.code,
      name: floor.name,
      elevationY: floor.elevationY,
      audioBed: floor.audioBed,
      zoneLoaded: loadRes.ok,
    };
  }

  function moveRyanToFloor(targetFloorId) {
    const floor = getFloor(targetFloorId);
    if (!floor) return { ok: false, code: 'INVALID_FLOOR' };
    roamingNPCs.ryan.floorId = targetFloorId;
    logActivity('ryan_floor_access', { floorId: targetFloorId, unrestrictedOverride: true }, 'SIMULATED');
    return {
      ok: true,
      floorId: targetFloorId,
      unrestrictedOverride: true,
      appearanceBlocked: true,
      studioOperational: true,
    };
  }

  function stepOompaRoaming() {
    const oompa = roamingNPCs.oompaLoompa;
    oompa.patrolIndex = (oompa.patrolIndex + 1) % oompa.patrolRoute.length;
    oompa.floorId = oompa.patrolRoute[oompa.patrolIndex];
    logActivity('oompa_roam_step', { floorId: oompa.floorId }, 'SIMULATED');
    return { ok: true, floorId: oompa.floorId, patrolIndex: oompa.patrolIndex };
  }

  function converseWithEmployee(employeeName, prompt, isLiveBackend = false) {
    const mode = isLiveBackend ? 'LIVE' : 'SIMULATED';
    const lower = String(prompt || '').toLowerCase();
    if (employeeName === 'Ryan') {
      const mutating = /(delete|deploy|spend|merge\s+main|substitute\s+voice)/.test(lower);
      if (mutating) {
        return {
          ok: false,
          mode,
          speaker: 'Ryan',
          code: 'RYAN_READONLY_GUARD',
          reply: 'Read-only command guard active. Escalating request to JINX Central Command.',
        };
      }
      logActivity('employee_conversation', { speaker: 'Ryan', prompt }, mode);
      return {
        ok: true,
        mode,
        speaker: 'Ryan',
        voiceLock: roamingNPCs.ryan.voiceLock,
        appearanceStatus: roamingNPCs.ryan.appearanceStatus,
        reply: `Ryan (Orus voice-locked stand-in) reporting from Floor ${roamingNPCs.ryan.floorId}: studio operational across all 7 levels.`,
      };
    }
    logActivity('employee_conversation', { speaker: employeeName, prompt }, mode);
    return {
      ok: true,
      mode,
      speaker: employeeName,
      reply: `${employeeName} acknowledged "${prompt}" (${mode} channel).`,
    };
  }

  function interactWorkstation(workstationId, floorId, projectTask, isLiveBackend = false) {
    const mode = isLiveBackend ? 'LIVE' : 'SIMULATED';
    const state = {
      workstationId,
      floorId,
      projectTask,
      status: 'ACTIVE',
      mode,
      updatedUtc: new Date().toISOString(),
    };
    workstationStates.set(workstationId, state);
    logActivity('workstation_interact', state, mode);
    return { ok: true, state };
  }

  function exportWorldState() {
    return JSON.stringify({
      schema: 'crush3d_worldbuilder_015_state_v1',
      tierId: activeTier.tierId,
      lightingPresetId: lightingPreset.id,
      player: { ...player, position: { ...player.position } },
      loadedFloors: [...loadedZones.values()].map((z) => z.floorId),
      roamingNPCs: {
        ryanFloor: roamingNPCs.ryan.floorId,
        oompaFloor: roamingNPCs.oompaLoompa.floorId,
        oompaPatrolIndex: roamingNPCs.oompaLoompa.patrolIndex,
      },
      workstations: [...workstationStates.values()],
    });
  }

  function importWorldState(serialized) {
    const parsed = typeof serialized === 'string' ? JSON.parse(serialized) : serialized;
    if (!parsed || parsed.schema !== 'crush3d_worldbuilder_015_state_v1') return false;
    setDeviceTier(parsed.tierId || 'macbook_neo');
    setLightingPreset(parsed.lightingPresetId || 'studio_day');
    loadedZones.clear();
    for (const fl of parsed.loadedFloors || [0]) loadZone(fl, 'SIMULATED');
    if (parsed.player) {
      player.floorId = parsed.player.floorId ?? 0;
      player.position = { ...parsed.player.position };
      player.yawRad = parsed.player.yawRad ?? 0;
    }
    if (parsed.roamingNPCs) {
      roamingNPCs.ryan.floorId = parsed.roamingNPCs.ryanFloor ?? 0;
      roamingNPCs.oompaLoompa.floorId = parsed.roamingNPCs.oompaFloor ?? 0;
      roamingNPCs.oompaLoompa.patrolIndex = parsed.roamingNPCs.oompaPatrolIndex ?? 0;
    }
    workstationStates.clear();
    for (const ws of parsed.workstations || []) {
      workstationStates.set(ws.workstationId, ws);
    }
    return true;
  }

  function getDepartmentCount() {
    return WORLD_FLOORS.reduce((acc, f) => acc + f.departments.length, 0);
  }

  function getWorldTelemetry() {
    return {
      palette: GHOST_GLASS_PALETTE,
      activeTier,
      lightingPreset,
      floorsTotal: WORLD_FLOORS.length,
      departmentsTotal: getDepartmentCount(),
      loadedZones: [...loadedZones.keys()],
      loadedMemoryMB: getLoadedMemoryMB(),
      player: { ...player },
      roamingNPCs,
      workstationsActive: workstationStates.size,
      activityCounts: {
        total: activityLog.length,
        simulated: activityLog.filter((a) => a.mode === 'SIMULATED').length,
        live: activityLog.filter((a) => a.mode === 'LIVE').length,
      },
    };
  }

  // Initialize Ground Floor (G) lazily on boot
  loadZone(0, 'SIMULATED');

  return {
    getFloor,
    loadZone,
    unloadZone,
    setDeviceTier,
    setLightingPreset,
    moveFirstPerson,
    takeElevator,
    moveRyanToFloor,
    stepOompaRoaming,
    converseWithEmployee,
    interactWorkstation,
    exportWorldState,
    importWorldState,
    getDepartmentCount,
    getWorldTelemetry,
  };
}
