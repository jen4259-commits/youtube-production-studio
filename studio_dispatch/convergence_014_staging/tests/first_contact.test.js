import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApiClient } from '../src/apiClient.js';
import { createDriveDispatchBridge } from '../src/driveDispatchBridge.js';
import { createNeuralNexus } from '../src/neuralNexus.js';
import { createPersistence } from '../src/persistence.js';
import { createRyanReadonlyCommand } from '../src/ryanReadonlyCommand.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const hqSrc = () => readFileSync(join(root, 'src/hqElevatorAndFloors.js'), 'utf8');

describe('First Contact package coherence', () => {
  it('has API contracts doc', () => assert.ok(existsSync(join(root, 'docs/API_CONTRACTS.md'))));
  it('has staging config', () => assert.ok(existsSync(join(root, 'config/staging.lightning.json'))));
  it('has integration runner', () => assert.ok(existsSync(join(root, 'scripts/run_integration_tests.mjs'))));
});

describe('Seven floors and anchors', () => {
  const src = hqSrc();
  it('7 floor ids 0-6', () => {
    for (let i = 0; i <= 6; i++) assert.ok(src.includes(`id: ${i}`), `floor ${i}`);
  });
  it('JenX Executive Penthouse', () => assert.ok(src.includes('JenX') && src.includes('Executive Penthouse')));
  it('Cat Lobby', () => assert.ok(src.includes("executive: 'Cat'")));
  it('Oompa and Ryan anchors', () => {
    assert.ok(src.includes('anchor_oompa'));
    assert.ok(src.includes('Oompa_Loompa'));
    assert.ok(src.includes("characterRef: 'Ryan'"));
  });
});

describe('Persistence across restart simulation', () => {
  it('save and load receipts', () => {
    const p = createPersistence();
    p.clear();
    p.save({ assignments: [{ id: 'a1' }], receipts: [{ id: 'r1' }], seenIds: ['x'] });
    const loaded = p.load();
    assert.equal(loaded.receipts[0].id, 'r1');
    assert.ok(loaded.seenIds.includes('x'));
    p.clear();
  });
});

describe('Auth expiry and offline recovery', () => {
  it('unreachable host queues POST', async () => {
    const api = createApiClient({ baseUrl: 'http://127.0.0.1:9' });
    await assert.rejects(() => api.post('/api/dispatch/receipts', { id: 't' }));
    assert.ok(api.getStatus().offlineQueueLength >= 1);
  });
});

describe('Dispatch duplicate prevention', () => {
  it('second identical receipt id fails', async () => {
    const api = createApiClient({ baseUrl: '' });
    const drive = createDriveDispatchBridge(api);
    await drive.submitReceipt({ id: 'fc_dup_1' });
    const r2 = await drive.submitReceipt({ id: 'fc_dup_1' });
    assert.equal(r2.ok, false);
  });
});

describe('Restricted Ryan readonly E2E command', () => {
  const nexus = createNeuralNexus();
  const ryan = createRyanReadonlyCommand(nexus);
  it('allows status', () => {
    const r = ryan.execute('status');
    assert.equal(r.execution_enabled, false);
    assert.ok(r.ok);
    assert.ok(r.snapshot);
  });
  it('rejects mutate-like utterance', () => {
    const r = ryan.execute('delete all production jobs');
    assert.equal(r.ok, false);
    assert.equal(r.intent, 'rejected');
  });
});

describe('Touch elevator contract present', () => {
  it('raycastElevatorButton exists', () => assert.ok(hqSrc().includes('raycastElevatorButton')));
});

describe('Detective gameplay preserved', () => {
  const src = readFileSync(join(root, 'src/detectiveMysteryPrototype.js'), 'utf8');
  it('case title present', () => assert.ok(src.includes('Lamp That Would Not Sleep')));
});

describe('Actual vs external connections', () => {
  it('docs distinguish contract vs live backend', () => {
    const doc = readFileSync(join(root, 'docs/API_CONTRACTS.md'), 'utf8');
    assert.ok(doc.includes('Actual vs simulated') || doc.includes('offline'));
  });
});
