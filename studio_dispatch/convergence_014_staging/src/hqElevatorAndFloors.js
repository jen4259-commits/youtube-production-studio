/**
 * HQ — Canonical seven-level executive allocation
 * 6 JenX · 5 JINX · 4 Orion · 3 Vesper · 2 NOC · 1 Perplex · 0 Cat
 * Ryan: unrestricted navigation. Touch + keyboard elevator.
 */

import * as THREE from 'three';

/** Canonical floor registry (do not renumber without founder clearance) */
export const FLOOR_REGISTRY = [
  { id: 0, name: 'Lobby & Studio Operations', y: 0,  executive: 'Cat', department: 'Lobby & Studio Operations' },
  { id: 1, name: 'Research & Asset Intelligence', y: 8,  executive: 'Perplex', department: 'Research & Asset Intelligence' },
  { id: 2, name: 'Animation & Character Production', y: 16, executive: 'NOC', department: 'Animation & Character Production' },
  { id: 3, name: 'Gaming & Immersive Experiences', y: 24, executive: 'Vesper Quill', department: 'Gaming & Immersive Experiences' },
  { id: 4, name: 'Engineering & Infrastructure', y: 32, executive: 'Orion Sterling', department: 'Engineering & Infrastructure' },
  { id: 5, name: 'Central Command & Production', y: 40, executive: 'JINX', department: 'Central Command & Production' },
  { id: 6, name: 'Executive Penthouse', y: 48, executive: 'JenX', department: 'Executive Penthouse' }
];

/**
 * Department → floor reconciliation (24 departments mapped; none deleted)
 * Departments stack under their executive floor.
 */
export const DEPARTMENT_FLOOR_MAP = [
  { department: 'Lobby & Studio Operations', floor: 0 },
  { department: 'Guest Services', floor: 0 },
  { department: 'Studio Gate & Security', floor: 0 },
  { department: 'Research & Asset Intelligence', floor: 1 },
  { department: 'Licensing & Provenance', floor: 1 },
  { department: 'Vault & Catalog', floor: 1 },
  { department: 'Animation & Character Production', floor: 2 },
  { department: 'Rigging & Facial Performance', floor: 2 },
  { department: 'Character Continuity', floor: 2 },
  { department: 'Gaming & Immersive Experiences', floor: 3 },
  { department: 'Detective & Narrative Games', floor: 3 },
  { department: 'Playtest & QA', floor: 3 },
  { department: 'Engineering & Infrastructure', floor: 4 },
  { department: 'Cloud & GPU Orchestration', floor: 4 },
  { department: 'Communications (Orion)', floor: 4 },
  { department: 'Central Command & Production', floor: 5 },
  { department: 'Integration Engineering', floor: 5 },
  { department: 'Production Pipeline', floor: 5 },
  { department: 'Executive Penthouse', floor: 6 },
  { department: 'Founder Office', floor: 6 },
  { department: 'Media Intelligence', floor: 3 },
  { department: 'Audience Engagement', floor: 3 },
  { department: 'Archives & Concierge', floor: 2 },
  { department: 'Animal Actors Liaison', floor: 0 }
];

/** Named anchors — compatible with Noctis character assets */
export const EMPLOYEE_ANCHORS = [
  { id: 'anchor_jenx', floor: 6, role: 'Founder', characterRef: 'JenX', x: 0, z: -2 },
  { id: 'anchor_jinx', floor: 5, role: 'Central Command & Production', characterRef: 'JinX', x: -3, z: 0 },
  { id: 'anchor_orion', floor: 4, role: 'Engineering & Infrastructure', characterRef: 'Orion_Sterling', x: 2, z: -1 },
  { id: 'anchor_vesper', floor: 3, role: 'Gaming & Immersive Experiences', characterRef: 'Vesper_Quill', x: -4, z: -2.2 },
  { id: 'anchor_noc', floor: 2, role: 'Animation & Character Production', characterRef: 'NOC', x: 2, z: 1 },
  { id: 'anchor_noctis', floor: 2, role: 'Archives & Concierge', characterRef: 'Noctis-0', x: -2, z: 2 },
  { id: 'anchor_perplex', floor: 1, role: 'Research & Asset Intelligence', characterRef: 'Perplex', x: 3, z: 2 },
  { id: 'anchor_cat', floor: 0, role: 'Lobby & Studio Operations', characterRef: 'Cat', x: -2, z: -3 },
  { id: 'anchor_oompa', floor: 0, role: 'Studio Operations Support', characterRef: 'Oompa_Loompa', x: 2.5, z: -3 },
  { id: 'anchor_ryan', floor: 0, role: 'Studio Collaborator (unrestricted floors)', characterRef: 'Ryan', x: 0, z: -2 }
];

export function createHQElevatorAndFloors(scene, options = {}) {
  const root = new THREE.Group();
  root.name = 'HQ_ElevatorAndFloors';
  scene.add(root);

  const floors = new Map();
  let currentFloorId = 0;
  let moving = false;
  let targetY = 1.3;

  // Shaft
  const shaft = new THREE.Mesh(
    new THREE.BoxGeometry(2.4, 56, 2.4),
    new THREE.MeshPhysicalMaterial({
      color: 0xa78bfa, transmission: 0.85, transparent: true, opacity: 0.25,
      roughness: 0.05, metalness: 0.1, side: THREE.DoubleSide
    })
  );
  shaft.position.set(-10, 28, 8);
  root.add(shaft);

  FLOOR_REGISTRY.forEach((f) => {
    const plate = new THREE.Mesh(
      new THREE.CircleGeometry(10, 40),
      new THREE.MeshStandardMaterial({
        color: 0x12081f, metalness: 0.55, roughness: 0.4, transparent: true,
        opacity: f.id === 0 ? 0.12 : 0.5
      })
    );
    plate.rotation.x = -Math.PI / 2;
    plate.position.set(0, f.y, 0);
    plate.visible = f.id === 0 || f.id === 3;
    root.add(plate);

    const door = new THREE.Mesh(
      new THREE.BoxGeometry(1.6, 2.4, 0.12),
      new THREE.MeshStandardMaterial({
        color: 0x1e1035, metalness: 0.7, roughness: 0.25,
        emissive: 0x4c1d95, emissiveIntensity: 0.15
      })
    );
    door.position.set(0, f.y + 1.2, -9.5);
    door.userData = { interactive: true, type: 'executive_door', floorId: f.id };
    root.add(door);
    floors.set(f.id, { ...f, plate, door });
  });

  const car = new THREE.Mesh(
    new THREE.BoxGeometry(2.0, 2.6, 2.0),
    new THREE.MeshPhysicalMaterial({
      color: 0x2e1065, transmission: 0.35, transparent: true, opacity: 0.7,
      metalness: 0.4, roughness: 0.2
    })
  );
  car.position.set(-10, 1.3, 8);
  car.name = 'ElevatorCar';
  root.add(car);

  // Touch-accessible elevator panel (iPad-friendly hit targets)
  const panelGroup = new THREE.Group();
  panelGroup.name = 'ElevatorPanel';
  panelGroup.position.set(-8.5, 1.6, 8);
  const panelBg = new THREE.Mesh(
    new THREE.PlaneGeometry(1.1, 2.4),
    new THREE.MeshPhysicalMaterial({
      color: 0xa78bfa, transmission: 0.55, transparent: true, opacity: 0.5, side: THREE.DoubleSide
    })
  );
  panelGroup.add(panelBg);

  const buttonMeshes = [];
  FLOOR_REGISTRY.forEach((f, i) => {
    const btn = new THREE.Mesh(
      new THREE.CircleGeometry(0.12, 16),
      new THREE.MeshStandardMaterial({
        color: 0x7c3aed, emissive: 0x7c3aed, emissiveIntensity: 0.4, metalness: 0.5, roughness: 0.3
      })
    );
    // 7 buttons stacked — large enough for finger/stylus
    btn.position.set(0, 0.95 - i * 0.3, 0.02);
    btn.userData = { interactive: true, type: 'elevator_button', floorId: f.id };
    btn.name = `ElevBtn_${f.id}`;
    panelGroup.add(btn);
    buttonMeshes.push(btn);
  });
  root.add(panelGroup);

  // Anchors
  const anchorMeshes = [];
  EMPLOYEE_ANCHORS.forEach((a) => {
    const floor = FLOOR_REGISTRY.find((f) => f.id === a.floor);
    const y = (floor?.y ?? 0) + 0.04;
    const m = new THREE.Mesh(
      new THREE.CylinderGeometry(0.4, 0.4, 0.05, 20),
      new THREE.MeshPhysicalMaterial({
        color: 0xc4b5fd, emissive: 0x7c3aed, emissiveIntensity: 0.3,
        transparent: true, opacity: 0.6, transmission: 0.3
      })
    );
    m.position.set(a.x, y, a.z);
    m.name = a.id;
    m.userData = {
      interactive: true, type: 'employee_anchor',
      anchorId: a.id, characterRef: a.characterRef, role: a.role, floor: a.floor
    };
    root.add(m);
    anchorMeshes.push({ ...a, mesh: m });
  });

  function goToFloor(floorId, camera) {
    const f = floors.get(floorId);
    if (!f || moving) return false;
    currentFloorId = floorId;
    targetY = f.y + 1.3;
    moving = true;
    floors.forEach((fl, id) => {
      fl.plate.visible = id === 0 || id === 3 || id === floorId;
    });
    buttonMeshes.forEach((b) => {
      b.material.emissiveIntensity = b.userData.floorId === floorId ? 0.85 : 0.35;
    });
    if (camera) camera.position.y = f.y + 1.65;
    return true;
  }

  /** Ryan unrestricted: any floor always allowed */
  function canNavigate(characterRef, floorId) {
    if (characterRef === 'Ryan') return true;
    return floorId >= 0 && floorId <= 6;
  }

  function getCurrentFloor() {
    return FLOOR_REGISTRY.find((f) => f.id === currentFloorId);
  }

  function raycastElevatorButton(raycaster) {
    const hits = raycaster.intersectObjects(buttonMeshes, false);
    if (hits.length && hits[0].object.userData.type === 'elevator_button') {
      return hits[0].object.userData.floorId;
    }
    return null;
  }

  function update(dt) {
    if (moving) {
      const dy = targetY - car.position.y;
      if (Math.abs(dy) < 0.05) {
        car.position.y = targetY;
        moving = false;
      } else {
        car.position.y += Math.sign(dy) * Math.min(Math.abs(dy), 10 * dt);
      }
    }
  }

  return {
    root,
    goToFloor,
    canNavigate,
    getCurrentFloor,
    raycastElevatorButton,
    floors,
    anchorMeshes,
    buttonMeshes,
    update,
    FLOOR_REGISTRY,
    EMPLOYEE_ANCHORS,
    DEPARTMENT_FLOOR_MAP
  };
}
