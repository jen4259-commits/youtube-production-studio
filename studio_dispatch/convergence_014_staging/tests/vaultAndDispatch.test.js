import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  createInteractiveAssetVault,
  VAULT_STATUS,
} from '../src/interactiveAssetVault.js';
import {
  createPersistentDispatchLedger,
  DISPATCH_FOLDER_IDS,
} from '../src/persistentDispatchLedger.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, '..');

function createMemoryStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
  };
}

test('Vault & Dispatch 1: Interactive Asset Vault search, drag-and-drop payload, and 0.25m snapping', () => {
  const vault = createInteractiveAssetVault({ snapMeters: 0.25, maxMemoryMB: 128 });

  const floor3Placeable = vault.searchAssets({ floor: 3, onlyPlaceable: true });
  assert.ok(floor3Placeable.length >= 3, 'Floor 3 should expose approved & stand-in placeable assets');

  const drag = vault.createDragPayload('prop_detective_lamp_01', 'floor3_vault_drawer');
  assert.equal(drag.ok, true);
  assert.equal(drag.mime, 'application/x-crush3d-vault-asset');

  const drop = vault.handleDropPayload(drag.payload, 3, { x: 2.38, z: -1.14 }, { placedBy: 'Noctis-0' });
  assert.equal(drop.placed, true);
  assert.equal(drop.record.floor, 3);
  assert.equal(drop.record.position.y, 24);
  assert.equal(drop.record.position.x, 2.5);
  assert.equal(drop.record.position.z, -1.25);
});

test('Vault & Dispatch 2: Fail-closed governance blocks Ryan_Approved.glb and HOLD assets without blocking studio', () => {
  const vault = createInteractiveAssetVault({ maxMemoryMB: 128 });

  const blockedRyan = vault.validateAndPlace('char_ryan_approved_01', 2, { x: 0, z: 0 });
  assert.equal(blockedRyan.placed, false);
  assert.equal(blockedRyan.code, VAULT_STATUS.BLOCKED_APPEARANCE_APPROVAL_REQUIRED);
  assert.equal(blockedRyan.studioOperational, true);

  const blockedHold = vault.validateAndPlace('env_wonderland_pack_01', 3, { x: 1, z: 1 });
  assert.equal(blockedHold.placed, false);
  assert.equal(blockedHold.code, VAULT_STATUS.HOLD_LICENSE_AUDIT);
  assert.equal(blockedHold.studioOperational, true);

  const okDesk = vault.validateAndPlace('prop_ghost_glass_desk_01', 5, { x: 1.2, z: 3.4 });
  assert.equal(okDesk.placed, true);
  assert.equal(okDesk.record.floor, 5);
  assert.equal(okDesk.record.position.y, 40);
});

test('Vault & Dispatch 3: Memory budget guard rejects oversized placement cleanly', () => {
  const vault = createInteractiveAssetVault({ maxMemoryMB: 64 });
  const oversized = vault.validateAndPlace('env_oversized_raw_scan', 3, { x: 0, z: 0 });
  assert.equal(oversized.placed, false);
  assert.equal(oversized.code, 'MEMORY_BUDGET_EXCEEDED');
  assert.equal(vault.getVaultSummary().placedCount, 0);
});

test('Vault & Dispatch 4: Persistent Dispatch Ledger preserves idempotency across restart', async () => {
  const storage = createMemoryStorage();
  const mockApi = {
    get: async () => ({
      items: [
        { message_id: '20261216-CONVERGENCE-015-VESPER', recipient: 'Vesper Quill' },
        { message_id: '20261216-CONVERGENCE-015-ORION', recipient: 'Orion Sterling' },
      ],
    }),
    post: async () => ({ status: 'ok' }),
  };

  const ledgerA = createPersistentDispatchLedger(mockApi, { storage, agentId: 'Noctis-0' });
  const firstPull = await ledgerA.pullAssignments();
  assert.equal(firstPull.ok, true);
  assert.equal(firstPull.assignments.length, 2);
  assert.equal(firstPull.duplicatesSkipped, 0);

  // Simulate process restart with same storage
  const ledgerB = createPersistentDispatchLedger(mockApi, { storage, agentId: 'Noctis-0' });
  const secondPull = await ledgerB.pullAssignments();
  assert.equal(secondPull.ok, true);
  assert.equal(secondPull.assignments.length, 0);
  assert.equal(secondPull.duplicatesSkipped, 2);
  assert.equal(ledgerB.getSeenCount(), 2);
});

test('Vault & Dispatch 5: Offline ACK/receipt outbox queues and flushes cleanly on reconnect', async () => {
  let online = false;
  const posted = [];
  const flakyApi = {
    get: async () => ({ items: [] }),
    post: async (endpoint, body) => {
      if (!online) throw new Error('NETWORK_OFFLINE');
      posted.push({ endpoint, body });
      return { ok: true };
    },
  };

  const ledger = createPersistentDispatchLedger(flakyApi, { storage: createMemoryStorage() });
  const ack = await ledger.acknowledge('20261216-CONVERGENCE-015-VESPER', 'Vesper Quill');
  assert.equal(ack.ok, false);
  assert.equal(ack.queued, true);

  const rcpt = await ledger.submitReceipt({ id: 'rcpt_case001_01', assignment_id: 'CASE-001' });
  assert.equal(rcpt.ok, false);
  assert.equal(rcpt.queued, true);
  assert.equal(ledger.getOutboxCount(), 2);

  // Duplicate receipt blocked even while offline
  const dup = await ledger.submitReceipt({ id: 'rcpt_case001_01', assignment_id: 'CASE-001' });
  assert.equal(dup.ok, false);
  assert.equal(dup.reason, 'duplicate_receipt');

  // Reconnect and flush
  online = true;
  const flush = await ledger.flushOutbox();
  assert.equal(flush.ok, true);
  assert.equal(flush.delivered, 2);
  assert.equal(flush.remaining, 0);
  assert.equal(posted.length, 2);
  assert.equal(ledger.getFolderIds().assignments, DISPATCH_FOLDER_IDS.assignments);
});

test('Vault & Dispatch 6: Floor 3 Detective Case 001 prop binding + persistent receipt & handover snapshot', async () => {
  const mysterySrc = fs.readFileSync(
    path.join(PROJECT_ROOT, 'src', 'detectiveMysteryPrototype.js'),
    'utf8'
  );
  assert.ok(mysterySrc.includes('The Lamp That Would Not Sleep'));
  assert.ok(mysterySrc.includes('case_lamp_001'));

  const vault = createInteractiveAssetVault({ snapMeters: 0.25, maxMemoryMB: 128 });
  const lampDrop = vault.validateAndPlace('prop_detective_lamp_01', 3, { x: 6.1, z: 2.0 }, { placedBy: 'Noctis-0' });
  assert.equal(lampDrop.placed, true);
  assert.equal(lampDrop.record.position.y, 24);

  const ledger = createPersistentDispatchLedger(
    { get: async () => ({ items: [] }), post: async () => ({ ok: true }) },
    { storage: createMemoryStorage(), agentId: 'Noctis-0' }
  );
  const rcpt = await ledger.submitReceipt({
    id: 'rcpt_detective_case_lamp_001',
    case_id: 'case_lamp_001',
    floor: 3,
    prop_placement_id: lampDrop.record.placementId,
  });
  assert.equal(rcpt.ok, true);

  const handover = ledger.buildHandoverSnapshot({
    branch: 'staging/convergence-014-vault-dispatch',
    blockers: ['Ryan_Approved.glb blocked pending JenX appearance approval'],
  });
  assert.equal(handover.actingCommand, 'Noctis-0');
  assert.equal(handover.mainBranchModified, false);
  assert.equal(handover.productionDeployed, false);
  assert.equal(handover.ledgerStats.completedReceipts, 1);
});
