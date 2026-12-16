/**
 * Floor 3 — Gaming & Immersive Experiences
 * Interactive workstations, employee placement points,
 * scene navigation, project integration.
 * Preserves ghost-glass aesthetic from Singularity/Embodiment.
 */

import * as THREE from 'three';

const FLOOR3_COLORS = {
  desk: 0x1a1228,
  screen: 0x0ea5e9,
  accent: 0x7c3aed,
  chair: 0x2e1065,
  placement: 0xa78bfa
};

export function createFloor3GameDepartment(scene, options = {}) {
  const root = new THREE.Group();
  root.name = 'Floor3_GameDepartment';
  // Elevated floor plate (HQ floor 3)
  root.position.y = options.floorY ?? 0;

  const stations = [];
  const placementPoints = [];
  const projects = new Map();

  // --- Floor plate (subtle grid, ghost-glass edge) ---
  const plate = new THREE.Mesh(
    new THREE.CircleGeometry(12, 48),
    new THREE.MeshStandardMaterial({
      color: 0x12081f,
      metalness: 0.6,
      roughness: 0.35,
      transparent: true,
      opacity: 0.92
    })
  );
  plate.rotation.x = -Math.PI / 2;
  plate.receiveShadow = true;
  plate.name = 'Floor3_Plate';
  root.add(plate);

  // Ghost-glass ring
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(11.6, 12, 64),
    new THREE.MeshPhysicalMaterial({
      color: 0xa78bfa,
      transmission: 0.7,
      transparent: true,
      opacity: 0.45,
      roughness: 0.1,
      metalness: 0.05,
      side: THREE.DoubleSide
    })
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.02;
  root.add(ring);

  // --- Workstations (4 interactive desks) ---
  function createWorkstation(id, x, z, label) {
    const group = new THREE.Group();
    group.name = `Workstation_${id}`;
    group.position.set(x, 0, z);

    const desk = new THREE.Mesh(
      new THREE.BoxGeometry(1.6, 0.08, 0.9),
      new THREE.MeshStandardMaterial({ color: FLOOR3_COLORS.desk, metalness: 0.5, roughness: 0.4 })
    );
    desk.position.y = 0.75;
    desk.castShadow = true;
    desk.userData = { interactive: true, type: 'workstation', id, label };
    group.add(desk);

    // Ghost-glass monitor
    const monitor = new THREE.Mesh(
      new THREE.PlaneGeometry(0.9, 0.55),
      new THREE.MeshPhysicalMaterial({
        color: FLOOR3_COLORS.screen,
        emissive: FLOOR3_COLORS.screen,
        emissiveIntensity: 0.35,
        transmission: 0.3,
        transparent: true,
        opacity: 0.85,
        roughness: 0.15
      })
    );
    monitor.position.set(0, 1.15, -0.35);
    monitor.userData = { interactive: true, type: 'monitor', stationId: id };
    group.add(monitor);

    // Chair
    const chair = new THREE.Mesh(
      new THREE.CylinderGeometry(0.28, 0.32, 0.45, 12),
      new THREE.MeshStandardMaterial({ color: FLOOR3_COLORS.chair, metalness: 0.3, roughness: 0.6 })
    );
    chair.position.set(0, 0.35, 0.55);
    group.add(chair);

    root.add(group);
    stations.push({ id, label, group, desk, monitor });
    return group;
  }

  createWorkstation('design', -4, -3, 'Systems Design');
  createWorkstation('prototype', 0, -4.5, 'Prototype Lab');
  createWorkstation('narrative', 4, -3, 'Narrative & Mystery');
  createWorkstation('qa', 0, 3.5, 'Playtest / QA');

  // --- Employee placement points (snap markers) ---
  function createPlacement(id, x, z, role) {
    const marker = new THREE.Mesh(
      new THREE.CylinderGeometry(0.35, 0.35, 0.04, 24),
      new THREE.MeshPhysicalMaterial({
        color: FLOOR3_COLORS.placement,
        emissive: FLOOR3_COLORS.accent,
        emissiveIntensity: 0.25,
        transparent: true,
        opacity: 0.55,
        transmission: 0.4
      })
    );
    marker.position.set(x, 0.03, z);
    marker.name = `Placement_${id}`;
    marker.userData = { interactive: true, type: 'placement', id, role, occupied: false };
    root.add(marker);
    placementPoints.push({ id, role, marker, occupiedBy: null });
    return marker;
  }

  createPlacement('lead', -4, -2.2, 'Game Director');
  createPlacement('designer', 0, -3.6, 'Systems Designer');
  createPlacement('writer', 4, -2.2, 'Mystery Writer');
  createPlacement('engineer', -2.5, 2.5, 'Engine Engineer');
  createPlacement('qa_lead', 2.5, 2.5, 'QA Lead');

  // --- Project board (ghost-glass vertical) ---
  const board = new THREE.Mesh(
    new THREE.PlaneGeometry(3.2, 1.8),
    new THREE.MeshPhysicalMaterial({
      color: 0xa78bfa,
      transmission: 0.75,
      transparent: true,
      opacity: 0.4,
      roughness: 0.08,
      metalness: 0.05,
      side: THREE.DoubleSide
    })
  );
  board.position.set(-7.5, 1.6, 0);
  board.rotation.y = Math.PI / 2;
  board.name = 'ProjectBoard';
  board.userData = { interactive: true, type: 'project_board' };
  root.add(board);

  // --- Register a project (e.g. detective prototype) ---
  function registerProject(id, meta) {
    projects.set(id, { id, ...meta, status: meta.status || 'active' });
  }

  function getProjects() {
    return [...projects.values()];
  }

  function occupyPlacement(placementId, employeeId) {
    const p = placementPoints.find((x) => x.id === placementId);
    if (!p || p.occupiedBy) return false;
    p.occupiedBy = employeeId;
    p.marker.userData.occupied = true;
    p.marker.material.emissiveIntensity = 0.55;
    return true;
  }

  function getStations() {
    return stations.map((s) => ({ id: s.id, label: s.label }));
  }

  function getPlacements() {
    return placementPoints.map((p) => ({
      id: p.id,
      role: p.role,
      occupied: !!p.occupiedBy,
      occupiedBy: p.occupiedBy
    }));
  }

  // Subtle living pulse on placement markers
  let t = 0;
  function update(dt) {
    t += dt;
    placementPoints.forEach((p, i) => {
      if (!p.occupiedBy) {
        p.marker.material.emissiveIntensity = 0.2 + Math.sin(t * 1.5 + i) * 0.08;
      }
    });
  }

  scene.add(root);

  return {
    root,
    registerProject,
    getProjects,
    occupyPlacement,
    getStations,
    getPlacements,
    update,
    stations,
    placementPoints
  };
}
