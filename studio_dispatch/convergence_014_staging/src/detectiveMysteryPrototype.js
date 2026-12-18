/**
 * Complete playable first case — "The Lamp That Would Not Sleep"
 * Evidence, interviews, shortlist, timeline, solve.
 * Family-safe. Keyboard accessible.
 */

import * as THREE from 'three';

export const CASE = {
  id: 'case_lamp_001',
  title: 'The Lamp That Would Not Sleep',
  logline: 'Someone keeps the Soundstage 0 lamp burning. Find out who — and why the clover key matters.'
};

const CLUES = [
  { id: 'ticket', name: 'Torn Stage Pass', description: 'Backstage pass for Soundstage 0, edge torn.', zone: 'stage' },
  { id: 'note', name: 'Sticky Note', description: '"Lamp stays on — night shift knows."', zone: 'office' },
  { id: 'key', name: 'Brass Clover Key', description: 'Small brass key with a clover stamp.', zone: 'props' },
  { id: 'photo', name: 'Polaroid', description: 'Sheep near the Breathing Lamp at dusk.', zone: 'farm' },
  { id: 'ledger', name: 'Props Ledger Page', description: 'Entry: "Amnesty set — do not strike lamp."', zone: 'archive' },
  { id: 'mug', name: 'Cold Coffee Mug', description: 'Night-engineer thermos, still warm at 06:00.', zone: 'engineering' }
];

const SUSPECTS = [
  { id: 'props_chief', name: 'Props Chief', alibi: 'Cataloging retired call sheets until 22:00.' },
  { id: 'night_engineer', name: 'Night Engineer', alibi: 'Says the lamp has always been on for safety.' },
  { id: 'barn_hand', name: 'Barn Hand', alibi: 'Walking Bramble on the Quiet Path.' },
  { id: 'archivist', name: 'Junior Archivist', alibi: 'Was in Memory Lane until close.' }
];

const TIMELINE = [
  { t: '21:40', event: 'Last official call sheet filed.' },
  { t: '22:15', event: 'Stage Pass tear captured on still camera.' },
  { t: '23:50', event: 'Lamp current draw remains high.' },
  { t: '06:00', event: 'Thermos found warm in engineering nook.' }
];

export function createDetectiveMysteryPrototype(scene, options = {}) {
  const root = new THREE.Group();
  root.name = 'DetectiveMystery_Case001';
  root.position.set(options.x ?? 6, options.y ?? 0, options.z ?? 2);

  const state = {
    collected: new Set(),
    shortlist: new Set(),
    interviewed: new Set(),
    solved: false,
    ending: null
  };

  const table = new THREE.Mesh(
    new THREE.CylinderGeometry(1.6, 1.7, 0.08, 32),
    new THREE.MeshPhysicalMaterial({
      color: 0x1e1b4b, metalness: 0.4, roughness: 0.3, transparent: true, opacity: 0.9
    })
  );
  table.position.y = 0.85;
  root.add(table);

  const clueMeshes = {};
  const tokenMat = new THREE.MeshStandardMaterial({
    color: 0xc4b5fd, emissive: 0x7c3aed, emissiveIntensity: 0.3, metalness: 0.5, roughness: 0.4
  });
  CLUES.forEach((clue, i) => {
    const angle = (i / CLUES.length) * Math.PI * 2;
    const token = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.05, 0.26), tokenMat.clone());
    token.position.set(Math.cos(angle) * 0.85, 0.95, Math.sin(angle) * 0.85);
    token.userData = { interactive: true, type: 'clue', clueId: clue.id };
    root.add(token);
    clueMeshes[clue.id] = token;
  });

  const plaques = {};
  SUSPECTS.forEach((s, i) => {
    const p = new THREE.Mesh(
      new THREE.PlaneGeometry(0.65, 0.32),
      new THREE.MeshPhysicalMaterial({
        color: 0xa78bfa, transmission: 0.5, transparent: true, opacity: 0.55, side: THREE.DoubleSide
      })
    );
    p.position.set(-1.5 + i * 1.0, 1.55, -1.4);
    p.userData = { interactive: true, type: 'suspect', suspectId: s.id };
    root.add(p);
    plaques[s.id] = p;
  });

  function collectClue(clueId) {
    if (state.collected.has(clueId)) return { ok: false, reason: 'already_collected' };
    const clue = CLUES.find((c) => c.id === clueId);
    if (!clue) return { ok: false, reason: 'unknown' };
    state.collected.add(clueId);
    const mesh = clueMeshes[clueId];
    if (mesh) {
      mesh.material.emissiveIntensity = 0.75;
      mesh.scale.setScalar(0.65);
    }
    return { ok: true, clue };
  }

  function toggleSuspect(suspectId) {
    if (state.shortlist.has(suspectId)) state.shortlist.delete(suspectId);
    else state.shortlist.add(suspectId);
    const p = plaques[suspectId];
    if (p) p.material.opacity = state.shortlist.has(suspectId) ? 0.9 : 0.55;
    return { shortlist: [...state.shortlist] };
  }

  function interview(suspectId) {
    state.interviewed.add(suspectId);
    const s = SUSPECTS.find((x) => x.id === suspectId);
    return { ok: true, name: s?.name, alibi: s?.alibi };
  }

  /**
   * Win: ticket + note + key + mug collected; shortlist only night_engineer.
   */
  function attemptSolve() {
    const need = ['ticket', 'note', 'key', 'mug'];
    const hasAll = need.every((id) => state.collected.has(id));
    const correct = state.shortlist.size === 1 && state.shortlist.has('night_engineer');
    if (hasAll && correct) {
      state.solved = true;
      state.ending = 'good';
      return {
        ok: true,
        ending: 'good',
        message: 'Case closed. The night engineer kept the Breathing Lamp on as a quiet signal that the studio was still safe for anyone working late. The clover key opens the props amnesty cabinet — where the original sticky-note tradition began.'
      };
    }
    return {
      ok: false,
      message: hasAll
        ? 'Evidence is complete, but the shortlist is wrong.'
        : `Evidence incomplete (${state.collected.size}/${CLUES.length} collected). Need ticket, note, key, and mug.`
    };
  }

  function getState() {
    return {
      case: CASE,
      collected: [...state.collected],
      shortlist: [...state.shortlist],
      interviewed: [...state.interviewed],
      solved: state.solved,
      ending: state.ending,
      clueTotal: CLUES.length,
      timeline: TIMELINE
    };
  }

  function handleInteract(userData) {
    if (!userData) return null;
    if (userData.type === 'clue') return collectClue(userData.clueId);
    if (userData.type === 'suspect') return toggleSuspect(userData.suspectId);
    return null;
  }

  scene.add(root);

  return {
    root,
    collectClue,
    toggleSuspect,
    interview,
    attemptSolve,
    getState,
    handleInteract,
    CLUES,
    SUSPECTS,
    TIMELINE,
    CASE
  };
}
