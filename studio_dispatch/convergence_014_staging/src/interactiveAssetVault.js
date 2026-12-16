/**
 * CrUsH-3D Interactive Asset Vault & Drag-and-Drop Library
 * Branch: staging/convergence-014-vault-dispatch
 *
 * Provides governed asset discovery, drag-and-drop placement payloads,
 * 0.25m spatial snapping across canonical Floors 0–6, memory budget guards,
 * and fail-closed enforcement for BLOCKED/HOLD assets (e.g., Ryan_Approved.glb)
 * without blocking approved studio operations.
 */

export const VAULT_STATUS = Object.freeze({
  APPROVED: 'APPROVED',
  STANDIN_ONLY: 'STANDIN_ONLY',
  HOLD_LICENSE_AUDIT: 'HOLD_LICENSE_AUDIT',
  BLOCKED_APPEARANCE_APPROVAL_REQUIRED: 'BLOCKED_APPEARANCE_APPROVAL_REQUIRED',
});

export const DEFAULT_VAULT_CATALOG = Object.freeze([
  {
    assetId: 'char_standin_neutral_01',
    name: 'STANDIN_NOT_RYAN_BROWSER_OPT.glb',
    category: 'character_rig',
    format: 'glb',
    sizeMB: 4.31,
    allowedFloors: [0, 1, 2, 3, 4, 5, 6],
    status: VAULT_STATUS.STANDIN_ONLY,
    sha256: 'fb1ede4c117e3b0d6175b6788760389446e6af9465d782b47b2da65257e299fa',
    tags: ['character', 'standin', '67-blendshapes', 'browser-opt'],
  },
  {
    assetId: 'char_ryan_approved_01',
    name: 'Ryan_Approved.glb',
    category: 'character_rig',
    format: 'glb',
    sizeMB: 4.5,
    allowedFloors: [0, 1, 2, 3, 4, 5, 6],
    status: VAULT_STATUS.BLOCKED_APPEARANCE_APPROVAL_REQUIRED,
    blockReason: '0 approved Ryan visual references in Drive; JenX appearance sign-off required.',
    tags: ['ryan', 'blocked', 'governance-locked'],
  },
  {
    assetId: 'audio_ryan_voice_master',
    name: 'RYAN_APPROVED_VOICE_MASTER.wav',
    category: 'voice_master',
    format: 'wav',
    sizeMB: 0.86,
    allowedFloors: [0, 1, 2, 3, 4, 5, 6],
    status: VAULT_STATUS.APPROVED,
    sha256: 'bd67d3768d55e39c33dee414c483677a6ebef93076d768f3c775397757b516c0',
    voiceLock: 'CRUSH3D-RYAN-VOICE-ORUS-V1',
    tags: ['ryan', 'voice', 'orus', 'locked'],
  },
  {
    assetId: 'prop_detective_lamp_01',
    name: 'Detective_Soundstage0_BreathingLamp.glb',
    category: 'detective_prop',
    format: 'glb',
    sizeMB: 1.4,
    allowedFloors: [0, 3],
    status: VAULT_STATUS.APPROVED,
    tags: ['detective', 'case_lamp_001', 'floor3'],
  },
  {
    assetId: 'prop_ghost_glass_desk_01',
    name: 'Tier3_GhostGlass_Workstation.glb',
    category: 'hq_furniture',
    format: 'glb',
    sizeMB: 2.1,
    allowedFloors: [0, 1, 2, 3, 4, 5, 6],
    status: VAULT_STATUS.APPROVED,
    tags: ['workstation', 'ghost-glass', 'hq'],
  },
  {
    assetId: 'env_wonderland_pack_01',
    name: 'Wonderland_SetPiece_Hold.glb',
    category: 'environment',
    format: 'glb',
    sizeMB: 8.5,
    allowedFloors: [3],
    status: VAULT_STATUS.HOLD_LICENSE_AUDIT,
    blockReason: 'Pending Wonderland license evidence and Quaternius receipt verification.',
    tags: ['wonderland', 'hold', 'license-audit'],
  },
  {
    assetId: 'env_oversized_raw_scan',
    name: 'Unoptimized_Raw_Photogrammetry.glb',
    category: 'environment',
    format: 'glb',
    sizeMB: 180.0,
    allowedFloors: [2, 3],
    status: VAULT_STATUS.APPROVED,
    tags: ['unoptimized', 'budget-test'],
  },
]);

export function createInteractiveAssetVault(options = {}) {
  const snapMeters = options.snapMeters ?? 0.25;
  const maxMemoryMB = options.maxMemoryMB ?? 128.0;
  const catalog = new Map();
  const placements = new Map();
  let usedMemoryMB = 0;

  for (const item of options.catalog ?? DEFAULT_VAULT_CATALOG) {
    catalog.set(item.assetId, { ...item });
  }

  function snapCoord(v) {
    return Math.round(Number(v || 0) / snapMeters) * snapMeters;
  }

  function searchAssets(filter = {}) {
    const q = (filter.query || '').trim().toLowerCase();
    return [...catalog.values()].filter((item) => {
      if (filter.category && item.category !== filter.category) return false;
      if (filter.status && item.status !== filter.status) return false;
      if (typeof filter.floor === 'number' && !item.allowedFloors.includes(filter.floor)) return false;
      if (filter.onlyPlaceable) {
        if (
          item.status !== VAULT_STATUS.APPROVED &&
          item.status !== VAULT_STATUS.STANDIN_ONLY
        ) {
          return false;
        }
      }
      if (q) {
        const hay = `${item.assetId} ${item.name} ${item.category} ${(item.tags || []).join(' ')}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function createDragPayload(assetId, sourcePanel = 'vault_drawer') {
    const asset = catalog.get(assetId);
    if (!asset) {
      return { ok: false, error: 'ASSET_NOT_FOUND', assetId };
    }
    return {
      ok: true,
      mime: 'application/x-crush3d-vault-asset',
      payload: JSON.stringify({
        assetId: asset.assetId,
        name: asset.name,
        category: asset.category,
        status: asset.status,
        sizeMB: asset.sizeMB,
        sourcePanel,
        createdUtc: new Date().toISOString(),
      }),
    };
  }

  function validateAndPlace(assetId, targetFloor, rawPosition = { x: 0, z: 0 }, meta = {}) {
    const asset = catalog.get(assetId);
    if (!asset) {
      return { placed: false, code: 'ASSET_NOT_FOUND', studioOperational: true };
    }
    if (asset.status === VAULT_STATUS.BLOCKED_APPEARANCE_APPROVAL_REQUIRED) {
      return {
        placed: false,
        code: VAULT_STATUS.BLOCKED_APPEARANCE_APPROVAL_REQUIRED,
        reason: asset.blockReason,
        studioOperational: true,
      };
    }
    if (asset.status === VAULT_STATUS.HOLD_LICENSE_AUDIT) {
      return {
        placed: false,
        code: VAULT_STATUS.HOLD_LICENSE_AUDIT,
        reason: asset.blockReason,
        studioOperational: true,
      };
    }
    if (typeof targetFloor !== 'number' || targetFloor < 0 || targetFloor > 6) {
      return { placed: false, code: 'INVALID_FLOOR', studioOperational: true };
    }
    if (!asset.allowedFloors.includes(targetFloor)) {
      return { placed: false, code: 'FLOOR_NOT_PERMITTED', studioOperational: true };
    }
    if (usedMemoryMB + asset.sizeMB > maxMemoryMB) {
      return {
        placed: false,
        code: 'MEMORY_BUDGET_EXCEEDED',
        usedMemoryMB,
        assetSizeMB: asset.sizeMB,
        maxMemoryMB,
        studioOperational: true,
      };
    }

    const placementId = `plc_${placements.size + 1}_${asset.assetId}`;
    const snapped = {
      x: snapCoord(rawPosition.x),
      y: targetFloor * 8,
      z: snapCoord(rawPosition.z),
    };
    const record = {
      placementId,
      assetId: asset.assetId,
      name: asset.name,
      category: asset.category,
      status: asset.status,
      floor: targetFloor,
      position: snapped,
      sizeMB: asset.sizeMB,
      placedBy: meta.placedBy || 'Noctis-0',
      placedUtc: new Date().toISOString(),
    };
    placements.set(placementId, record);
    usedMemoryMB = Number((usedMemoryMB + asset.sizeMB).toFixed(3));
    return {
      placed: true,
      code: 'PLACED_OK',
      record,
      usedMemoryMB,
      remainingMemoryMB: Number((maxMemoryMB - usedMemoryMB).toFixed(3)),
      studioOperational: true,
    };
  }

  function handleDropPayload(serializedPayload, targetFloor, rawPosition = { x: 0, z: 0 }, meta = {}) {
    try {
      const parsed = typeof serializedPayload === 'string'
        ? JSON.parse(serializedPayload)
        : serializedPayload;
      if (!parsed || !parsed.assetId) {
        return { placed: false, code: 'INVALID_DROP_PAYLOAD', studioOperational: true };
      }
      return validateAndPlace(parsed.assetId, targetFloor, rawPosition, meta);
    } catch (err) {
      return { placed: false, code: 'MALFORMED_DROP_JSON', error: err.message, studioOperational: true };
    }
  }

  function removePlacement(placementId) {
    const rec = placements.get(placementId);
    if (!rec) return { removed: false, code: 'PLACEMENT_NOT_FOUND' };
    placements.delete(placementId);
    usedMemoryMB = Math.max(0, Number((usedMemoryMB - rec.sizeMB).toFixed(3)));
    return { removed: true, placementId, usedMemoryMB };
  }

  function getVaultSummary() {
    return {
      catalogCount: catalog.size,
      placedCount: placements.size,
      usedMemoryMB,
      maxMemoryMB,
      snapMeters,
      blockedAssets: [...catalog.values()]
        .filter((a) => a.status !== VAULT_STATUS.APPROVED && a.status !== VAULT_STATUS.STANDIN_ONLY)
        .map((a) => ({ assetId: a.assetId, status: a.status })),
      placements: [...placements.values()],
    };
  }

  return {
    searchAssets,
    createDragPayload,
    validateAndPlace,
    handleDropPayload,
    removePlacement,
    getVaultSummary,
  };
}
