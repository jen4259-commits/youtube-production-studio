/**
 * HQ Expansion — Multi-floor HQ + complete detective case
 * Preserves Ryan, ghost-glass, Floor 3, Singularity/Embodiment features.
 */

import * as THREE from 'three';
import { WebGPURenderer } from 'three/webgpu';

import { createStudioEnvironment } from './studioEnvironment.js';
import { createGhostGlassUI } from './ghostGlassUI.js';
import { createAssetManager } from './assetManager.js';
import { createPerformanceMonitor } from './performanceMonitor.js';
import { createRyanCharacter } from './ryanCharacter.js';
import { createInputController } from './inputController.js';
import { createVoiceLockBridge } from './voiceLockBridge.js';
import { createDirectorBridge } from './directorBridge.js';
import { createFloor3GameDepartment } from './floor3GameDepartment.js';
import { createDetectiveMysteryPrototype } from './detectiveMysteryPrototype.js';
import { createHQElevatorAndFloors, FLOOR_REGISTRY } from './hqElevatorAndFloors.js';
import { createLivingProductionSystem } from './livingProductionSystem.js';
import { createNeuralNexus } from './neuralNexus.js';
import { createRyanGestureController } from './ryanGesturePolish.js';
import { createActivityWorkstationUI } from './activityWorkstationUI.js';

async function createRenderer(canvas) {
  let renderer, backend = 'webgl';
  try {
    if (navigator.gpu) {
      const adapter = await navigator.gpu.requestAdapter();
      if (adapter) {
        renderer = new WebGPURenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
        await renderer.init();
        backend = 'webgpu';
      }
    }
  } catch (e) { console.warn('[HQ] WebGPU fallback', e.message); }
  if (!renderer) renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  return { renderer, backend };
}

async function boot() {
  const canvas = document.getElementById('studio-canvas');
  const { renderer, backend } = await createRenderer(canvas);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0a0612);
  scene.fog = new THREE.FogExp2(0x0a0612, 0.01);

  const camera = new THREE.PerspectiveCamera(70, window.innerWidth / window.innerHeight, 0.08, 250);
  camera.position.set(0, 1.65, 6);

  const studio = createStudioEnvironment(scene, renderer);
  scene.add(studio.root);
  const ui = createGhostGlassUI(scene, camera, renderer);
  const assets = createAssetManager(scene, camera, renderer, canvas);
  const ryan = createRyanCharacter(scene);
  const voiceLock = createVoiceLockBridge();
  const director = createDirectorBridge(ryan, voiceLock);

  const floor3 = createFloor3GameDepartment(scene, { floorY: 0 });
  floor3.registerProject('detective_mystery_v1', { title: 'The Lamp That Would Not Sleep', status: 'playable' });
  floor3.occupyPlacement('lead', 'vesper_quill');

  const mystery = createDetectiveMysteryPrototype(scene, { x: 6, z: 1 });
  const hq = createHQElevatorAndFloors(scene);
  const living = createLivingProductionSystem();
  const nexus = createNeuralNexus();
  const ryanGestures = createRyanGestureController(ryan, { reducedMotion: false });
  const activityUI = createActivityWorkstationUI(nexus);
  ryanGestures.play('RYAN_IDLE_CALM_01');
  // seed heartbeats for Cat monitor demo
  nexus.recordHeartbeat('emp_cat', { jobProgress: 0.4, health: 'ok' });
  nexus.recordHeartbeat('emp_vesper', { jobProgress: 0.7, health: 'ok' });
  nexus.recordHeartbeat('emp_jinx', { jobProgress: 0.2, health: 'ok' });
  console.info('[Living HQ] Employees:', living.listEmployees().length, 'Projects:', living.listProjects().length);

  
  // Touch / click elevator buttons (iPad-accessible)
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  function onPointerElevator(event) {
    const rect = canvas.getBoundingClientRect();
    const clientX = event.clientX ?? event.touches?.[0]?.clientX;
    const clientY = event.clientY ?? event.touches?.[0]?.clientY;
    if (clientX == null) return;
    pointer.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const floorId = hq.raycastElevatorButton(raycaster);
    if (floorId != null) {
      hq.goToFloor(floorId, camera);
      console.info('[HQ] Touch elevator → floor', floorId);
    }
  }
  canvas.addEventListener('click', onPointerElevator);
  canvas.addEventListener('touchend', onPointerElevator, { passive: true });

  const input = createInputController(camera, canvas, {
    onInteract: () => studio.toggleDoor?.(studio.doors?.[0])
  });

  document.addEventListener('keydown', (e) => {
    // Floors 0-5
    if (e.code.startsWith('Digit') && !e.shiftKey) {
      const n = parseInt(e.code.replace('Digit', ''), 10);
      if (n >= 0 && n <= 6) {
        hq.goToFloor(n);
        // Move camera eye height roughly with floor for prototype navigation
        const f = FLOOR_REGISTRY.find((x) => x.id === n);
        if (f) camera.position.y = f.y + 1.65;
        console.info('[HQ] Floor', n, f?.name);
      }
    }
    if (e.code === 'KeyC') {
      const st = mystery.getState();
      const next = mystery.CLUES.find((c) => !st.collected.includes(c.id));
      if (next) console.info('[Case] Collected:', mystery.collectClue(next.id).clue?.name);
    }
    if (e.code === 'Digit1' && e.shiftKey) mystery.toggleSuspect('props_chief');
    if (e.code === 'Digit2' && e.shiftKey) mystery.toggleSuspect('night_engineer');
    if (e.code === 'Digit3' && e.shiftKey) mystery.toggleSuspect('barn_hand');
    if (e.code === 'Digit4' && e.shiftKey) mystery.toggleSuspect('archivist');
    if (e.code === 'Enter') console.info('[Case]', mystery.attemptSolve().message);
    if (e.code === 'KeyG') {
      const r = ryanGestures.play('RYAN_GEST_WELCOME_01');
      console.info('[Ryan Gesture]', r);
    }
    if (e.code === 'KeyU') {
      console.info('[Activity UI]', activityUI.snapshot());
    }
    if (e.code === 'KeyN') {
      console.info('[Nexus] Health', nexus.getServiceHealth());
      console.info('[Nexus] Workstations', nexus.listWorkstations().length);
    }
    if (e.code === 'KeyH') {
      nexus.handoffTask({ fromEmployeeId: 'emp_vesper', toEmployeeId: 'emp_perplex', task: 'review_clues', projectId: 'detective_mystery_v1' });
      console.info('[Nexus] Handoff', nexus.getHandoffs().slice(-1)[0]);
    }
    if (e.code === 'KeyL') {
      console.info('[Living] Roster', living.listEmployees());
      console.info('[Living] Monitor', living.opsMonitorSnapshot());
    }
    if (e.code === 'KeyJ') {
      // JenX command center sample
      console.info('[JenX]', living.executiveCommand('list_status'));
    }
    if (e.code === 'KeyV') {
      console.info('[Ryan Voice]', living.ryanVoiceCommand('assign task to Vesper'));
    }
    if (e.code === 'KeyI') {
      const id = [...mystery.SUSPECTS][0]?.id;
      if (id) console.info('[Interview]', mystery.interview(id));
    }
  });

  const perf = createPerformanceMonitor(renderer, scene);
  window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  const clock = new THREE.Clock();
  function frame() {
    requestAnimationFrame(frame);
    const dt = Math.min(clock.getDelta(), 0.05);
    input.update(dt);
    studio.update(dt);
    ui.update(dt);
    assets.update(dt);
    ryan.update(dt);
    floor3.update(dt);
    hq.update(dt);
    perf.update(dt);
    renderer.render(scene, camera);
  }
  frame();

  window.CrUsH3D = {
    scene, camera, renderer, backend,
    studio, ui, assets, ryan, voiceLock, director,
    floor3, mystery, hq, living, nexus, ryanGestures, activityUI, perf,
    version: '0.3.0-hq-expansion'
  };
  console.info('[HQ Expansion] Floors:', FLOOR_REGISTRY.length, 'Anchors:', hq.anchorMeshes.length);
}

boot().catch((e) => console.error(e));
