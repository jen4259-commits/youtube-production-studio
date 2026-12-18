import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { createApiClient } from '../src/apiClient.js';
import { createDriveDispatchBridge } from '../src/driveDispatchBridge.js';
import { createNeuralNexus, WORKSTATION_REGISTRY } from '../src/neuralNexus.js';

describe('API client offline recovery', () => {
  const api = createApiClient({ baseUrl: 'http://127.0.0.1:9' }); // unreachable
  it('queues failed POST', async () => {
    await assert.rejects(() => api.post('/api/x', { a: 1 }));
    assert.ok(api.getStatus().offlineQueueLength >= 1);
  });
  it('status reports disconnected', () => {
    assert.equal(api.getStatus().connected, false);
  });
});

describe('Drive dispatch duplicate prevention', () => {
  const api = createApiClient({ baseUrl: '' });
  const drive = createDriveDispatchBridge(api);
  it('folder map has AI Dispatch ids', () => {
    const m = drive.getFolderMap();
    assert.ok(m.assignments);
    assert.ok(m.completed);
  });
  it('duplicate receipt rejected', async () => {
    // force local path without network by using submit after manual push
    const r1 = await drive.submitReceipt({ id: 'rcpt_test_1', employeeId: 'emp_x' });
    // second with same id
    drive._seen?.add?.('x'); // no-op safety
    const r2 = await drive.submitReceipt({ id: 'rcpt_test_1', employeeId: 'emp_x' });
    assert.equal(r2.ok, false);
    assert.equal(r2.reason, 'duplicate_receipt');
  });
});

describe('Neural Nexus', () => {
  const nexus = createNeuralNexus();
  it('has 24 workstations', () => assert.equal(WORKSTATION_REGISTRY.length, 24));
  it('workstation links projects', () => {
    const ws = nexus.getWorkstation('ws_gaming');
    assert.ok(ws.projects.some((p) => p.id === 'detective_mystery_v1'));
  });
  it('heartbeats feed Cat health', () => {
    nexus.recordHeartbeat('w1', { jobProgress: 0.5, health: 'ok' });
    const h = nexus.getServiceHealth();
    assert.ok(h.total >= 1);
    assert.ok(h.living);
  });
  it('collaboration message + handoff', () => {
    nexus.sendMessage({ from: 'emp_vesper', to: 'emp_jinx', text: 'need review', department: 'Gaming' });
    assert.ok(nexus.getConversations().length >= 1);
    const ho = nexus.handoffTask({
      fromEmployeeId: 'emp_vesper',
      toEmployeeId: 'emp_perplex',
      task: 'assets',
      projectId: 'detective_mystery_v1'
    });
    assert.ok(ho.id);
  });
  it('Ryan to JINX router dry-run', () => {
    const r = nexus.ryanToJinx('status please');
    assert.equal(r.to, 'JINX');
    assert.equal(r.execution_enabled, false);
  });
  it('completeAndReceipt returns structure', async () => {
    nexus.living.assignTask('emp_oompa', { task: 'test', projectId: 'live_ops' });
    nexus.living.startWork('emp_oompa');
    const r = await nexus.completeAndReceipt('emp_oompa', { ok: true });
    assert.ok(r.completion.ok);
  });
});


it('dispatch defaults never send private folder IDs and authenticated SSE stays closed', async (t) => {
  const calls = [];
  const stub = { post: async (path, body) => { calls.push([path, body]); return {}; } };
  const drive = createDriveDispatchBridge(stub);
  await drive.acknowledge('assignment-test', 'staff-test');
  assert.equal(calls[0][1].folder_route, 'inProgress');
  assert.equal('folder_hint' in calls[0][1], false);
  const old = globalThis.EventSource;
  t.after(() => { if (old === undefined) delete globalThis.EventSource; else globalThis.EventSource = old; });
  let opened = false;
  globalThis.EventSource = class { constructor() { opened = true; } };
  const api = createApiClient();
  api.setAuth('synthetic');
  assert.equal(api.connectEventStream(), null);
  assert.equal(opened, false);
});
