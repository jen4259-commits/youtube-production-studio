/**
 * Tier-three transparent ghost-glass interfaces
 * No bulky boxes. Sapphire / purple tinted glass panels.
 */

import * as THREE from 'three';

export function createGhostGlassUI(scene, camera, renderer) {
  const root = new THREE.Group();
  root.name = 'GhostGlassUI';
  scene.add(root);

  const glassMat = new THREE.MeshPhysicalMaterial({
    color: 0xa78bfa,
    metalness: 0.05,
    roughness: 0.08,
    transmission: 0.82,
    thickness: 0.4,
    transparent: true,
    opacity: 0.55,
    ior: 1.45,
    side: THREE.DoubleSide,
    depthWrite: false
  });

  // Floating status slab (top-right)
  const slab = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 1.1), glassMat);
  slab.position.set(3.2, 2.4, -2.5);
  slab.lookAt(camera.position);
  root.add(slab);

  // Thin edge frame (emissive sapphire line)
  const edgeGeo = new THREE.EdgesGeometry(new THREE.PlaneGeometry(2.4, 1.1));
  const edgeMat = new THREE.LineBasicMaterial({ color: 0x3b82f6, transparent: true, opacity: 0.7 });
  const edges = new THREE.LineSegments(edgeGeo, edgeMat);
  slab.add(edges);

  // Canvas texture for live text (performance backend, FPS, memory)
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  const tex = new THREE.CanvasTexture(canvas);
  const textMat = new THREE.MeshBasicMaterial({
    map: tex,
    transparent: true,
    depthWrite: false
  });
  const textPlane = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 1.0), textMat);
  textPlane.position.z = 0.02;
  slab.add(textPlane);

  function drawStatus(info = {}) {
    ctx.clearRect(0, 0, 512, 256);
    ctx.fillStyle = 'rgba(10,6,18,0.35)';
    ctx.fillRect(0, 0, 512, 256);
    ctx.font = '28px system-ui, sans-serif';
    ctx.fillStyle = '#e9d5ff';
    ctx.fillText('CrUsH-3D · Singularity', 24, 48);
    ctx.font = '22px system-ui, sans-serif';
    ctx.fillStyle = '#93c5fd';
    ctx.fillText(`Backend: ${info.backend || '—'}`, 24, 96);
    ctx.fillText(`FPS: ${info.fps ?? '—'}`, 24, 132);
    ctx.fillText(`Draw: ${info.drawCalls ?? '—'}`, 24, 168);
    ctx.fillText(`Geoms: ${info.geometries ?? '—'}`, 24, 204);
    tex.needsUpdate = true;
  }

  drawStatus({ backend: 'init' });

  function update(dt) {
    // Keep slab facing camera softly
    slab.quaternion.copy(camera.quaternion);
  }

  return {
    root,
    drawStatus,
    update,
    slab
  };
}
