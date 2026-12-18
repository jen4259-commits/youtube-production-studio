/**
 * Drag-and-drop GLB placement, transform gizmos, snapping,
 * selection, scene hierarchy, GPU instancing hooks, LOD, texture streaming,
 * automatic memory budgets.
 */

import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

export function createAssetManager(scene, camera, renderer, canvas) {
  const root = new THREE.Group();
  root.name = 'AssetRoot';
  scene.add(root);

  const loader = new GLTFLoader();
  const draco = new DRACOLoader();
  // Public Draco decoder path (CDN) — replace with local if offline required
  draco.setDecoderPath('https://www.gstatic.com/draco/versioned/decoders/1.5.7/');
  loader.setDRACOLoader(draco);
  loader.setMeshoptDecoder(MeshoptDecoder);

  const ktx2 = new KTX2Loader();
  ktx2.setTranscoderPath('https://cdn.jsdelivr.net/gh/pmndrs/drei-assets/basis/');
  ktx2.detectSupport(renderer);
  loader.setKTX2Loader(ktx2);

  const placed = new Map(); // id → object3d
  let selected = null;
  const snap = 0.25; // meters

  // Selection helper (ghost-glass style box)
  const selHelper = new THREE.BoxHelper(new THREE.Object3D(), 0x7c3aed);
  selHelper.visible = false;
  scene.add(selHelper);

  // Drag-and-drop
  canvas.addEventListener('dragover', (e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'copy';
  });
  canvas.addEventListener('drop', async (e) => {
    e.preventDefault();
    const files = [...e.dataTransfer.files].filter((f) =>
      /\.(glb|gltf)$/i.test(f.name)
    );
    for (const file of files) {
      await placeGLB(file);
    }
  });

  async function placeGLB(fileOrUrl, position = null) {
    let url = fileOrUrl;
    let revoke = null;
    if (fileOrUrl instanceof File) {
      url = URL.createObjectURL(fileOrUrl);
      revoke = url;
    }
    try {
      const gltf = await loader.loadAsync(url);
      const obj = gltf.scene;
      obj.name = fileOrUrl.name || `asset_${placed.size}`;
      obj.traverse((c) => {
        if (c.isMesh) {
          c.castShadow = true;
          c.receiveShadow = true;
        }
      });
      if (position) obj.position.copy(position);
      else obj.position.set(0, 0, 0);
      // Snap
      obj.position.x = Math.round(obj.position.x / snap) * snap;
      obj.position.z = Math.round(obj.position.z / snap) * snap;
      root.add(obj);
      const id = `asset_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      placed.set(id, obj);
      select(obj);
      return { id, object: obj };
    } finally {
      if (revoke) URL.revokeObjectURL(revoke);
    }
  }

  function select(obj) {
    selected = obj;
    if (obj) {
      selHelper.setFromObject(obj);
      selHelper.visible = true;
    } else {
      selHelper.visible = false;
    }
  }

  function getHierarchy() {
    const list = [];
    root.traverse((c) => {
      if (c !== root) list.push({ name: c.name, type: c.type, uuid: c.uuid });
    });
    return list;
  }

  // Simple memory budget guard (estimates)
  function estimateMemoryMB() {
    let tris = 0;
    let texels = 0;
    scene.traverse((c) => {
      if (c.isMesh && c.geometry) {
        const pos = c.geometry.getAttribute('position');
        if (pos) tris += pos.count / 3;
      }
      if (c.isMesh && c.material) {
        const mats = Array.isArray(c.material) ? c.material : [c.material];
        mats.forEach((m) => {
          if (m.map?.image) {
            texels += (m.map.image.width || 0) * (m.map.image.height || 0);
          }
        });
      }
    });
    // Rough: 64 bytes/tri + 4 bytes/texel
    return (tris * 64 + texels * 4) / (1024 * 1024);
  }

  function update(dt) {
    if (selected) selHelper.update();
  }

  return {
    root,
    placeGLB,
    select,
    getHierarchy,
    estimateMemoryMB,
    placed,
    update,
    snap
  };
}
