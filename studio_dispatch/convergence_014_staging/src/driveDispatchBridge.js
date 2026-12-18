/**
 * Google Drive AI_Dispatch bridge
 * Maps assignments / acknowledgments / receipts to Drive folder operations
 * via call_connected_tool-compatible payload shapes (executed by backend/Orion).
 * Client never holds OAuth secrets.
 */

const FOLDER_IDS = {
  dispatch: '1ZhDuGCCp18gk27xyvuv521xzZ2z4a2SF',
  assignments: '1ijnkO-GFJIBBPIaywVerheZq8fuqKQO_',
  inProgress: '17pVui8AF8y1vm2YN_5lhyxB4Agbt3-bQ',
  completed: '12XAC5sBlPilHNmUFkWnY0pRx2Ospc2vC'
};

export function createDriveDispatchBridge(apiClient, options = {}) {
  const seenAssignmentIds = new Set(); // duplicate prevention
  const localReceipts = [];

  function assignmentKey(a) {
    return a.assignment_id || a.id || JSON.stringify([a.title, a.employeeId, a.task]);
  }

  async function pullAssignments() {
    // Backend endpoint expected: GET /api/dispatch/assignments
    // Falls back to empty list offline
    try {
      const data = await apiClient.get('/api/dispatch/assignments');
      const list = Array.isArray(data) ? data : data?.items || [];
      const fresh = [];
      for (const a of list) {
        const key = assignmentKey(a);
        if (seenAssignmentIds.has(key)) continue;
        seenAssignmentIds.add(key);
        fresh.push(a);
      }
      return { ok: true, assignments: fresh, duplicatesSkipped: list.length - fresh.length };
    } catch (e) {
      return { ok: false, assignments: [], error: e.message, offline: true };
    }
  }

  async function acknowledge(assignmentId, employeeId) {
    const body = {
      assignment_id: assignmentId,
      employee_id: employeeId,
      status: 'acknowledged',
      ts: new Date().toISOString(),
      folder_hint: FOLDER_IDS.inProgress
    };
    try {
      const data = await apiClient.post('/api/dispatch/acknowledge', body);
      return { ok: true, data };
    } catch (e) {
      return { ok: false, error: e.message, queued: true, body };
    }
  }

  async function submitReceipt(receipt) {
    const id = receipt.id || `rcpt_${Date.now()}`;
    if (localReceipts.some((r) => r.id === id)) {
      return { ok: false, reason: 'duplicate_receipt' };
    }
    const body = {
      ...receipt,
      id,
      folder_hint: FOLDER_IDS.completed,
      ts: receipt.ts || new Date().toISOString()
    };
    localReceipts.push(body);
    try {
      const data = await apiClient.post('/api/dispatch/receipts', body);
      return { ok: true, data, id };
    } catch (e) {
      return { ok: false, error: e.message, queued: true, id };
    }
  }

  function getFolderMap() {
    return { ...FOLDER_IDS };
  }

  function getSeenCount() {
    return seenAssignmentIds.size;
  }

  return {
    pullAssignments,
    acknowledge,
    submitReceipt,
    getFolderMap,
    getSeenCount,
    _seen: seenAssignmentIds
  };
}
