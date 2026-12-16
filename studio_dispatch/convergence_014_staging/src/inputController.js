/**
 * Mac keyboard, iPad touch, Apple Pencil-friendly controls
 * First-person pointer-lock + fallback orbit / touch look
 */

import * as THREE from 'three';
import { PointerLockControls } from 'three/addons/controls/PointerLockControls.js';

export function createInputController(camera, canvas, { onInteract } = {}) {
  const controls = new PointerLockControls(camera, canvas);
  const velocity = new THREE.Vector3();
  const direction = new THREE.Vector3();
  const keys = new Set();

  const speed = 4.5;
  const eyeHeight = 1.65;

  // Keyboard
  document.addEventListener('keydown', (e) => {
    keys.add(e.code);
    if (e.code === 'KeyE' || e.code === 'Space') {
      // Interact / door
      onInteract?.({ userData: { door: true } });
    }
    if (e.code === 'KeyR') {
      // Reset position
      camera.position.set(0, eyeHeight, 4);
      velocity.set(0, 0, 0);
    }
  });
  document.addEventListener('keyup', (e) => keys.delete(e.code));

  // Click to lock (desktop)
  canvas.addEventListener('click', () => {
    if (!controls.isLocked) controls.lock();
  });

  // Touch look (iPad)
  let touchPrev = null;
  canvas.addEventListener(
    'touchstart',
    (e) => {
      if (e.touches.length === 1) {
        touchPrev = { x: e.touches[0].clientX, y: e.touches[0].clientY };
      }
    },
    { passive: true }
  );
  canvas.addEventListener(
    'touchmove',
    (e) => {
      if (!touchPrev || e.touches.length !== 1) return;
      const dx = e.touches[0].clientX - touchPrev.x;
      const dy = e.touches[0].clientY - touchPrev.y;
      camera.rotation.y -= dx * 0.004;
      camera.rotation.x -= dy * 0.004;
      camera.rotation.x = Math.max(-1.2, Math.min(1.2, camera.rotation.x));
      touchPrev = { x: e.touches[0].clientX, y: e.touches[0].clientY };
    },
    { passive: true }
  );
  canvas.addEventListener('touchend', () => (touchPrev = null));

  // Apple Pencil can be mapped the same as touch; pressure unused for navigation

  function update(dt) {
    velocity.x -= velocity.x * 8.0 * dt;
    velocity.z -= velocity.z * 8.0 * dt;

    direction.set(0, 0, 0);
    if (keys.has('KeyW') || keys.has('ArrowUp')) direction.z -= 1;
    if (keys.has('KeyS') || keys.has('ArrowDown')) direction.z += 1;
    if (keys.has('KeyA') || keys.has('ArrowLeft')) direction.x -= 1;
    if (keys.has('KeyD') || keys.has('ArrowRight')) direction.x += 1;
    direction.normalize();

    if (controls.isLocked || keys.size) {
      velocity.z += direction.z * speed * dt * 10;
      velocity.x += direction.x * speed * dt * 10;
    }

    controls.moveRight(velocity.x * dt);
    controls.moveForward(-velocity.z * dt);
    camera.position.y = eyeHeight; // keep eye height
  }

  return {
    controls,
    update,
    keys
  };
}
