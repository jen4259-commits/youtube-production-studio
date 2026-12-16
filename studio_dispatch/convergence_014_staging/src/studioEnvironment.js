/**
 * Walkable hyperrealistic studio environment
 * Aesthetics: black crushed diamond, sapphire, purple
 * PBR materials, cinematic lighting, reflections, shadows
 * Interactive studio doors
 */

import * as THREE from 'three';

const COLORS = {
  crushedBlack: 0x0a0612,
  diamond: 0x1a1428,
  sapphire: 0x1e3a8a,
  sapphireLight: 0x3b82f6,
  purple: 0x4c1d95,
  purpleBright: 0x7c3aed,
  ghostGlass: 0xa78bfa,
  warmKey: 0xffe4c4
};

export function createStudioEnvironment(scene, renderer) {
  const root = new THREE.Group();
  root.name = 'StudioEnvironment';

  // ------------------------------------------------------------------
  // Floor — walkable polished dark material with subtle reflection
  // ------------------------------------------------------------------
  const floorGeo = new THREE.PlaneGeometry(40, 40);
  const floorMat = new THREE.MeshStandardMaterial({
    color: COLORS.diamond,
    metalness: 0.75,
    roughness: 0.22,
    envMapIntensity: 1.2
  });
  const floor = new THREE.Mesh(floorGeo, floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  floor.name = 'StudioFloor';
  root.add(floor);

  // Grid helper (subtle, can be toggled)
  const grid = new THREE.GridHelper(40, 40, 0x2e1065, 0x1a0a2e);
  grid.material.opacity = 0.35;
  grid.material.transparent = true;
  grid.name = 'StudioGrid';
  root.add(grid);

  // ------------------------------------------------------------------
  // Walls — dark studio with sapphire accent strips
  // ------------------------------------------------------------------
  function makeWall(w, h, d, x, y, z, rotY = 0) {
    const geo = new THREE.BoxGeometry(w, h, d);
    const mat = new THREE.MeshStandardMaterial({
      color: COLORS.crushedBlack,
      metalness: 0.4,
      roughness: 0.55
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(x, y, z);
    mesh.rotation.y = rotY;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    return mesh;
  }

  const wallH = 6;
  root.add(makeWall(40, wallH, 0.3, 0, wallH / 2, -20)); // back
  root.add(makeWall(40, wallH, 0.3, 0, wallH / 2, 20));  // front
  root.add(makeWall(0.3, wallH, 40, -20, wallH / 2, 0)); // left
  root.add(makeWall(0.3, wallH, 40, 20, wallH / 2, 0));  // right

  // Sapphire accent light strips (emissive)
  const stripMat = new THREE.MeshStandardMaterial({
    color: COLORS.sapphire,
    emissive: COLORS.sapphireLight,
    emissiveIntensity: 0.65,
    metalness: 0.9,
    roughness: 0.15
  });
  [-19.7, 19.7].forEach((x) => {
    const strip = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.12, 38), stripMat);
    strip.position.set(x, 3.2, 0);
    root.add(strip);
  });

  // ------------------------------------------------------------------
  // Cinematic lighting
  // ------------------------------------------------------------------
  const ambient = new THREE.AmbientLight(0x2a1a4a, 0.35);
  root.add(ambient);

  const key = new THREE.DirectionalLight(COLORS.warmKey, 1.8);
  key.position.set(6, 12, 8);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.near = 0.5;
  key.shadow.camera.far = 50;
  key.shadow.camera.left = -15;
  key.shadow.camera.right = 15;
  key.shadow.camera.top = 15;
  key.shadow.camera.bottom = -15;
  key.shadow.bias = -0.0002;
  root.add(key);

  const fill = new THREE.DirectionalLight(COLORS.sapphireLight, 0.45);
  fill.position.set(-8, 6, -4);
  root.add(fill);

  const rim = new THREE.PointLight(COLORS.purpleBright, 1.2, 30, 2);
  rim.position.set(0, 4.5, -12);
  root.add(rim);

  // Soft ceiling panels
  const panelMat = new THREE.MeshStandardMaterial({
    color: 0x1e1035,
    emissive: 0x3b1d6e,
    emissiveIntensity: 0.25,
    metalness: 0.3,
    roughness: 0.7
  });
  for (let i = -2; i <= 2; i++) {
    for (let j = -2; j <= 2; j++) {
      const panel = new THREE.Mesh(new THREE.BoxGeometry(3.5, 0.08, 3.5), panelMat);
      panel.position.set(i * 5, 5.8, j * 5);
      root.add(panel);
    }
  }

  // ------------------------------------------------------------------
  // Interactive studio doors (simple sliding pair)
  // ------------------------------------------------------------------
  const doorGroup = new THREE.Group();
  doorGroup.name = 'StudioDoors';
  const doorMat = new THREE.MeshStandardMaterial({
    color: 0x12081f,
    metalness: 0.85,
    roughness: 0.18,
    transparent: true,
    opacity: 0.92
  });
  const doorL = new THREE.Mesh(new THREE.BoxGeometry(2.2, 3.4, 0.12), doorMat);
  doorL.position.set(-1.15, 1.7, -19.7);
  doorL.castShadow = true;
  doorL.userData = { door: true, side: 'left', open: false };
  const doorR = new THREE.Mesh(new THREE.BoxGeometry(2.2, 3.4, 0.12), doorMat);
  doorR.position.set(1.15, 1.7, -19.7);
  doorR.castShadow = true;
  doorR.userData = { door: true, side: 'right', open: false };
  doorGroup.add(doorL, doorR);
  root.add(doorGroup);

  // Simple collision / interaction helpers
  const doors = [doorL, doorR];
  let doorOpen = false;

  function toggleDoor(target) {
    doorOpen = !doorOpen;
    const offset = doorOpen ? 2.3 : 0;
    doorL.position.x = -1.15 - offset;
    doorR.position.x = 1.15 + offset;
    doors.forEach((d) => (d.userData.open = doorOpen));
  }

  // ------------------------------------------------------------------
  // Update (subtle emissive pulse for living-studio feel)
  // ------------------------------------------------------------------
  let t = 0;
  function update(dt) {
    t += dt;
    stripMat.emissiveIntensity = 0.55 + Math.sin(t * 0.7) * 0.12;
    rim.intensity = 1.1 + Math.sin(t * 0.5) * 0.15;
  }

  return {
    root,
    floor,
    doors,
    toggleDoor,
    update,
    COLORS
  };
}
