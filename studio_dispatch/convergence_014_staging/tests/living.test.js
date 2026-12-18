import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createLivingProductionSystem, ACTIVITY_STATES, EMPLOYEE_ROSTER } from '../src/livingProductionSystem.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');

describe('Living production system', () => {
  it('module exists', () => assert.ok(existsSync(join(root, 'src/livingProductionSystem.js'))));
  it('has 7 activity states', () => assert.equal(ACTIVITY_STATES.length, 7));
  it('roster includes JenX JINX Cat Ryan Vesper', () => {
    const names = EMPLOYEE_ROSTER.map((e) => e.name);
    for (const n of ['JenX', 'JINX', 'Cat', 'Ryan', 'Vesper Quill']) assert.ok(names.includes(n), n);
  });

  const living = createLivingProductionSystem();

  it('selectEmployee returns identity fields', () => {
    const e = living.selectEmployee('emp_vesper');
    assert.equal(e.name, 'Vesper Quill');
    assert.ok(e.department);
    assert.ok(Array.isArray(e.capabilities));
    assert.ok('state' in e);
  });

  it('assign → working → complete emits receipt', () => {
    const a = living.assignTask('emp_oompa', { projectId: 'live_ops', task: 'sweep_lobby' });
    assert.ok(a.ok);
    living.startWork('emp_oompa');
    const c = living.completeTask('emp_oompa', { notes: 'done' });
    assert.ok(c.ok);
    assert.ok(c.receipt.id);
    assert.ok(living.getReceipts().length >= 1);
  });

  it('inbox and queue populate', () => {
    living.assignTask('emp_perplex', { projectId: 'detective_mystery_v1', task: 'asset_check' });
    assert.ok(living.getInbox().length >= 1);
    assert.ok(living.getQueue().length >= 1);
  });

  it('blocked cannot assign', () => {
    living.setActivityState('emp_noc', 'blocked');
    const r = living.assignTask('emp_noc', { task: 'x' });
    assert.equal(r.ok, false);
    living.setActivityState('emp_noc', 'available');
  });

  it('JenX executiveCommand list_status', () => {
    const r = living.executiveCommand('list_status');
    assert.ok(r.ok);
    assert.ok(r.employees.length >= 5);
  });

  it('Cat opsMonitorSnapshot has byState', () => {
    const s = living.opsMonitorSnapshot();
    assert.ok(s.byState);
    assert.ok('available' in s.byState);
  });

  it('Ryan voice routes to JINX dry-run', () => {
    const r = living.ryanVoiceCommand('assign task please');
    assert.equal(r.to, 'JINX');
    assert.equal(r.execution_enabled, false);
  });

  it('event log only grows from verified calls', () => {
    const n = living.getEventLog().length;
    living.setActivityState('emp_cat', 'validating');
    assert.equal(living.getEventLog().length, n + 1);
  });
});

describe('HQ preservation', () => {
  it('canonical floors still present', () => {
    const src = readFileSync(join(root, 'src/hqElevatorAndFloors.js'), 'utf8');
    assert.ok(src.includes('Executive Penthouse'));
    assert.ok(src.includes('anchor_cat'));
    assert.ok(src.includes('anchor_oompa'));
  });
  it('main imports living system', () => {
    const main = readFileSync(join(root, 'src/main.js'), 'utf8');
    assert.ok(main.includes('createLivingProductionSystem'));
  });
});
