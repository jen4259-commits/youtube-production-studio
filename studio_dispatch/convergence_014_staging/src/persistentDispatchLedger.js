/**
 * CrUsH-3D Persistent Dispatch Ledger & Command Handover Bridge
 * Branch: staging/convergence-014-vault-dispatch
 *
 * Extends driveDispatchBridge with durable state serialization, idempotent
 * cross-restart assignment deduplication, offline ACK/receipt outbox queueing
 * with retry flush, and structured Command Handover snapshot generation.
 */

export const DISPATCH_FOLDER_IDS = Object.freeze({
  root: '1ZhDuGCCp18gk27xyvuv521xzZ2z4a2SF',
  directives: '1U7z8GzzUDQ4zwAWG7Mtojta27DOiEZ_0',
  assignments: '1ijnkO-GFJIBBPIaywVerheZq8fuqKQO_',
  inProgress: '17pVui8AF8y1vm2YN_5lhyxB4Agbt3-bQ',
  completed: '12XAC5sBlPilHNmUFkWnY0pRx2Ospc2vC',
  validation: '1wukRruOqiMSDDe4X7wp-9Y5XXMFXqe2U',
  blocked: '1uQlSZ6vzjJj5xyqvnDypajwjHrmLOmgT',
  approved: '1-mPB1xHJRcTxOod-CcUApiN2EqgNJ_vJ',
  archive: '1V5DdkEtXmi9foftGd_FXDC5QdAN8mNHN',
});

export function createPersistentDispatchLedger(apiClient, options = {}) {
  const storageKey = options.storageKey || 'crush3d_dispatch_ledger_v1';
  const storage = options.storage || null; // optional { getItem(k), setItem(k, v) }
  const agentId = options.agentId || 'Noctis-0';

  const state = {
    schema: 'crush3d_persistent_dispatch_ledger_v1',
    agentId,
    seenAssignmentIds: [],
    completedReceiptIds: [],
    outbox: [],
    lastSyncUtc: null,
  };

  const seenSet = new Set();
  const receiptSet = new Set();

  function persist() {
    state.seenAssignmentIds = [...seenSet];
    state.completedReceiptIds = [...receiptSet];
    if (storage && typeof storage.setItem === 'function') {
      storage.setItem(storageKey, JSON.stringify(state));
    }
  }

  function importState(raw) {
    const parsed = typeof raw === 'string' ? JSON.parse(raw) : raw;
    if (!parsed || typeof parsed !== 'object') return false;
    seenSet.clear();
    receiptSet.clear();
    for (const id of parsed.seenAssignmentIds || []) seenSet.add(id);
    for (const id of parsed.completedReceiptIds || []) receiptSet.add(id);
    state.outbox = Array.isArray(parsed.outbox) ? parsed.outbox.map((x) => ({ ...x })) : [];
    state.lastSyncUtc = parsed.lastSyncUtc || null;
    persist();
    return true;
  }

  function exportState() {
    persist();
    return JSON.stringify(state);
  }

  if (storage && typeof storage.getItem === 'function') {
    const saved = storage.getItem(storageKey);
    if (saved) importState(saved);
  }

  function assignmentKey(a) {
    return a.message_id || a.assignment_id || a.id || JSON.stringify([a.title, a.recipient]);
  }

  async function pullAssignments() {
    try {
      const data = await apiClient.get('/api/dispatch/assignments');
      const list = Array.isArray(data) ? data : data?.items || [];
      const fresh = [];
      for (const item of list) {
        const key = assignmentKey(item);
        if (seenSet.has(key)) continue;
        seenSet.add(key);
        fresh.push(item);
      }
      state.lastSyncUtc = new Date().toISOString();
      persist();
      return {
        ok: true,
        assignments: fresh,
        duplicatesSkipped: list.length - fresh.length,
        totalSeen: seenSet.size,
      };
    } catch (err) {
      return { ok: false, offline: true, assignments: [], error: err.message };
    }
  }

  async function enqueueOrSend(endpoint, payload, kind) {
    try {
      const data = await apiClient.post(endpoint, payload);
      state.lastSyncUtc = new Date().toISOString();
      persist();
      return { ok: true, queued: false, data };
    } catch (err) {
      const entry = {
        outboxId: `obx_${Date.now()}_${state.outbox.length + 1}`,
        kind,
        endpoint,
        payload,
        queuedUtc: new Date().toISOString(),
        attempts: 1,
        lastError: err.message,
      };
      state.outbox.push(entry);
      persist();
      return { ok: false, queued: true, outboxId: entry.outboxId, error: err.message };
    }
  }

  async function acknowledge(assignmentId, employeeId = agentId) {
    const payload = {
      assignment_id: assignmentId,
      employee_id: employeeId,
      status: 'acknowledged',
      folder_id: DISPATCH_FOLDER_IDS.inProgress,
      ts: new Date().toISOString(),
    };
    return enqueueOrSend('/api/dispatch/acknowledge', payload, 'acknowledge');
  }

  async function submitReceipt(receipt) {
    const id = receipt.id || receipt.assignment_id || `rcpt_${Date.now()}`;
    if (receiptSet.has(id)) {
      return { ok: false, reason: 'duplicate_receipt', id };
    }
    receiptSet.add(id);
    const payload = {
      ...receipt,
      id,
      folder_id: DISPATCH_FOLDER_IDS.completed,
      ts: receipt.ts || new Date().toISOString(),
    };
    const res = await enqueueOrSend('/api/dispatch/receipts', payload, 'receipt');
    return { ...res, id };
  }

  async function flushOutbox() {
    const remaining = [];
    let delivered = 0;
    for (const entry of state.outbox) {
      try {
        await apiClient.post(entry.endpoint, entry.payload);
        delivered += 1;
      } catch (err) {
        remaining.push({
          ...entry,
          attempts: entry.attempts + 1,
          lastError: err.message,
        });
      }
    }
    state.outbox = remaining;
    state.lastSyncUtc = new Date().toISOString();
    persist();
    return {
      ok: remaining.length === 0,
      delivered,
      remaining: remaining.length,
    };
  }

  function buildHandoverSnapshot(meta = {}) {
    persist();
    return {
      schema: 'crush3d_command_handover_v1',
      actingCommand: agentId,
      commandHierarchy: {
        primary: 'JINX',
        firstDeputy: 'Noctis-0',
        secondDeputy: 'Vesper Quill',
      },
      branch: meta.branch || 'staging/convergence-014-vault-dispatch',
      mainBranchModified: false,
      productionDeployed: false,
      folders: { ...DISPATCH_FOLDER_IDS },
      ledgerStats: {
        seenAssignments: seenSet.size,
        completedReceipts: receiptSet.size,
        pendingOutbox: state.outbox.length,
        lastSyncUtc: state.lastSyncUtc,
      },
      testResults: meta.testResults || null,
      blockers: meta.blockers || [],
      nextActions: meta.nextActions || [],
      generatedUtc: new Date().toISOString(),
    };
  }

  return {
    pullAssignments,
    acknowledge,
    submitReceipt,
    flushOutbox,
    exportState,
    importState,
    buildHandoverSnapshot,
    getFolderIds: () => ({ ...DISPATCH_FOLDER_IDS }),
    getOutboxCount: () => state.outbox.length,
    getSeenCount: () => seenSet.size,
  };
}
