/**
 * Ryan — Embodiment 008
 * Realistic rigged character loader with ARKit morph targets,
 * lip-sync weight application, gesture clip playback.
 * Appearance lock preserved. Loads approved GLB when provided.
 */

import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';

const ARKIT_52 = [
  'eyeBlinkLeft','eyeLookDownLeft','eyeLookInLeft','eyeLookOutLeft','eyeLookUpLeft','eyeSquintLeft','eyeWideLeft',
  'eyeBlinkRight','eyeLookDownRight','eyeLookInRight','eyeLookOutRight','eyeLookUpRight','eyeSquintRight','eyeWideRight',
  'jawForward','jawLeft','jawRight','jawOpen',
  'mouthClose','mouthFunnel','mouthPucker','mouthLeft','mouthRight',
  'mouthSmileLeft','mouthSmileRight','mouthFrownLeft','mouthFrownRight',
  'mouthDimpleLeft','mouthDimpleRight','mouthStretchLeft','mouthStretchRight',
  'mouthRollLower','mouthRollUpper','mouthShrugLower','mouthShrugUpper',
  'mouthPressLeft','mouthPressRight','mouthLowerDownLeft','mouthLowerDownRight',
  'mouthUpperUpLeft','mouthUpperUpRight',
  'browDownLeft','browDownRight','browInnerUp','browOuterUpLeft','browOuterUpRight',
  'cheekPuff','cheekSquintLeft','cheekSquintRight',
  'noseSneerLeft','noseSneerRight','tongueOut'
];

export function createRyanCharacter(scene, options = {}) {
  const root = new THREE.Group();
  root.name = 'RyanCharacter';
  scene.add(root);

  let meshRoot = null;
  let morphMeshes = [];
  let mixer = null;
  let currentAction = null;
  let clips = new Map();
  let ready = false;
  let loadError = null;

  const bodyMat = new THREE.MeshStandardMaterial({
    color: 0x2a1a3a, metalness: 0.3, roughness: 0.55
  });
  const placeholder = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.28, 1.1, 6, 12), bodyMat);
  body.position.y = 0.95; body.castShadow = true;
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.22, 16, 16), bodyMat);
  head.position.y = 1.75; head.castShadow = true;
  placeholder.add(body, head);
  root.add(placeholder);
  root.position.set(0, 0, -2);

  const blendState = Object.fromEntries(ARKIT_52.map((n) => [n, 0]));

  function findMorphMeshes(obj) {
    const list = [];
    obj.traverse((c) => {
      if (c.isMesh && c.morphTargetDictionary && c.morphTargetInfluences) {
        list.push(c);
      }
    });
    return list;
  }

  async function loadApprovedMesh(url) {
    if (!url) {
      loadError = 'No approved mesh URL provided — using placeholder';
      return false;
    }
    const loader = new GLTFLoader();
    const draco = new DRACOLoader();
    draco.setDecoderPath('https://www.gstatic.com/draco/versioned/decoders/1.5.7/');
    loader.setDRACOLoader(draco);

    try {
      const gltf = await loader.loadAsync(url);
      if (meshRoot) root.remove(meshRoot);
      root.remove(placeholder);

      meshRoot = gltf.scene;
      meshRoot.name = 'RyanApprovedMesh';
      meshRoot.traverse((c) => {
        if (c.isMesh) {
          c.castShadow = true;
          c.receiveShadow = true;
        }
      });
      root.add(meshRoot);

      morphMeshes = findMorphMeshes(meshRoot);
      if (gltf.animations?.length) {
        mixer = new THREE.AnimationMixer(meshRoot);
        gltf.animations.forEach((clip) => clips.set(clip.name, clip));
      }

      ready = true;
      loadError = null;
      console.info('[Ryan] Approved mesh loaded. Morph meshes: ' + morphMeshes.length + ', clips: ' + clips.size);
      return true;
    } catch (err) {
      loadError = err.message;
      console.warn('[Ryan] Approved mesh load failed, keeping placeholder:', err.message);
      return false;
    }
  }

  function applyExpression(weights = {}, immediate = false) {
    for (const [k, v] of Object.entries(weights)) {
      if (k in blendState) {
        const target = Math.min(1, Math.max(0, Number(v) || 0));
        blendState[k] = immediate ? target : THREE.MathUtils.lerp(blendState[k], target, 0.35);
      }
    }
    for (const mesh of morphMeshes) {
      const dict = mesh.morphTargetDictionary;
      const infl = mesh.morphTargetInfluences;
      for (const [name, value] of Object.entries(blendState)) {
        if (name in dict) infl[dict[name]] = value;
      }
    }
    if (!ready) {
      const smile = ((blendState.mouthSmileLeft || 0) + (blendState.mouthSmileRight || 0)) / 2;
      head.scale.setScalar(1 + smile * 0.04);
    }
  }

  function applyLipSyncFrame(weights = {}) {
    applyExpression(weights, true);
  }

  function playGesture(clipId, opts = {}) {
    if (!mixer || !clips.has(clipId)) {
      console.info('[Ryan] Gesture requested (no clip yet):', clipId);
      return false;
    }
    if (currentAction) currentAction.fadeOut(0.2);
    const action = mixer.clipAction(clips.get(clipId));
    action.reset().setLoop(opts.loop ? THREE.LoopRepeat : THREE.LoopOnce, opts.loop ? Infinity : 1);
    action.clampWhenFinished = true;
    action.fadeIn(0.2).play();
    currentAction = action;
    return true;
  }

  function update(dt) {
    if (mixer) mixer.update(dt);
  }

  return {
    root,
    loadApprovedMesh,
    applyExpression,
    applyLipSyncFrame,
    playGesture,
    update,
    getBlendshapeState: () => ({ ...blendState }),
    isReady: () => ready,
    getLoadError: () => loadError,
    listClips: () => [...clips.keys()],
    morphMeshCount: () => morphMeshes.length
  };
}
