/**
 * OPERATION LIVING HEADQUARTERS
 * Operational interface for actual production studio.
 * Employee selection, workstations, dispatch queues, activity states.
 * No fabricated live telemetry — states are event-driven from verified local events only.
 */

/** Activity states driven by verified backend events only */
export const ACTIVITY_STATES = [
  'available',
  'assigned',
  'working',
  'rendering',
  'validating',
  'blocked',
  'completed'
];

/** Seed roster — identity, department, project, capabilities (proposal; Noctis-compatible refs) */
export const EMPLOYEE_ROSTER = [
  { id: 'emp_jenx', name: 'JenX', department: 'Executive Penthouse', floor: 6, role: 'Founder', capabilities: ['command', 'approval', 'strategy'], project: null, task: null, state: 'available' },
  { id: 'emp_jinx', name: 'JINX', department: 'Central Command & Production', floor: 5, role: 'Lead Integration', capabilities: ['integration', 'routing', 'pipeline'], project: 'studio_integration', task: null, state: 'available' },
  { id: 'emp_orion', name: 'Orion Sterling', department: 'Engineering & Infrastructure', floor: 4, role: 'Infrastructure', capabilities: ['comms', 'cloud', 'gpu_orchestration'], project: null, task: null, state: 'available' },
  { id: 'emp_vesper', name: 'Vesper Quill', department: 'Gaming & Immersive Experiences', floor: 3, role: 'Game Director', capabilities: ['design', 'prototype', 'narrative_systems'], project: 'detective_mystery_v1', task: 'case_expansion', state: 'working' },
  { id: 'emp_noc', name: 'NOC', department: 'Animation & Character Production', floor: 2, role: 'Character Production', capabilities: ['animation', 'rigging', 'facial'], project: null, task: null, state: 'available' },
  { id: 'emp_noctis', name: 'Noctis-0', department: 'Animation & Character Production', floor: 2, role: 'Archives & Concierge', capabilities: ['continuity', 'memory', 'intelligence'], project: 'ryan_intelligence', task: null, state: 'available' },
  { id: 'emp_perplex', name: 'Perplex', department: 'Research & Asset Intelligence', floor: 1, role: 'Assets & Licensing', capabilities: ['licensing', 'catalog', 'retrieval'], project: null, task: null, state: 'available' },
  { id: 'emp_cat', name: 'Cat', department: 'Lobby & Studio Operations', floor: 0, role: 'Studio Operations', capabilities: ['monitoring', 'ops', 'gate'], project: 'live_ops', task: 'monitor_lobby', state: 'working' },
  { id: 'emp_oompa', name: 'Oompa Loompa', department: 'Lobby & Studio Operations', floor: 0, role: 'Ops Support', capabilities: ['support', 'errands'], project: null, task: null, state: 'available' },
  { id: 'emp_ryan', name: 'Ryan', department: 'Lobby & Studio Operations', floor: 0, role: 'Studio Collaborator', capabilities: ['voice', 'direction', 'unrestricted_nav'], project: null, task: null, state: 'available' }
];

export function createLivingProductionSystem(options = {}) {
  const employees = new Map(EMPLOYEE_ROSTER.map((e) => [e.id, { ...e }]));
  const projectRegistry = new Map([
    ['detective_mystery_v1', { id: 'detective_mystery_v1', title: 'The Lamp That Would Not Sleep', department: 'Gaming & Immersive Experiences', status: 'active' }],
    ['ryan_intelligence', { id: 'ryan_intelligence', title: 'Ryan Intelligence & Voice Lock', department: 'Animation & Character Production', status: 'active' }],
    ['studio_integration', { id: 'studio_integration', title: 'Studio Integration Pipeline', department: 'Central Command & Production', status: 'active' }],
    ['live_ops', { id: 'live_ops', title: 'Lobby & Live Operations', department: 'Lobby & Studio Operations', status: 'active' }]
  ]);

  /** Dispatch: assignment queue + completion receipts (local, verified events only) */
  const inbox = [];
  const queue = [];
  const receipts = [];
  const eventLog = []; // verified local events only — no fabricated telemetry

  function logEvent(type, payload) {
    const ev = { type, payload, ts: new Date().toISOString() };
    eventLog.push(ev);
    return ev;
  }

  function selectEmployee(id) {
    const e = employees.get(id);
    if (!e) return null;
    return {
      id: e.id,
      name: e.name,
      department: e.department,
      floor: e.floor,
      role: e.role,
      capabilities: [...e.capabilities],
      project: e.project,
      task: e.task,
      state: e.state
    };
  }

  function setActivityState(employeeId, state, reason = '') {
    if (!ACTIVITY_STATES.includes(state)) return { ok: false, reason: 'invalid_state' };
    const e = employees.get(employeeId);
    if (!e) return { ok: false, reason: 'unknown_employee' };
    const prev = e.state;
    e.state = state;
    logEvent('activity_state', { employeeId, from: prev, to: state, reason });
    return { ok: true, employeeId, state };
  }

  function assignTask(employeeId, { projectId, task, from = 'dispatch' }) {
    const e = employees.get(employeeId);
    if (!e) return { ok: false, reason: 'unknown_employee' };
    if (e.state === 'blocked') return { ok: false, reason: 'blocked' };
    e.project = projectId || e.project;
    e.task = task;
    e.state = 'assigned';
    const item = { id: `asg_${Date.now()}`, employeeId, projectId, task, from, status: 'queued' };
    queue.push(item);
    inbox.push({ type: 'assignment', ...item });
    logEvent('assignment', item);
    return { ok: true, item };
  }

  function startWork(employeeId) {
    return setActivityState(employeeId, 'working', 'startWork');
  }

  function completeTask(employeeId, result = {}) {
    const e = employees.get(employeeId);
    if (!e) return { ok: false, reason: 'unknown_employee' };
    const receipt = {
      id: `rcpt_${Date.now()}`,
      employeeId,
      name: e.name,
      project: e.project,
      task: e.task,
      result,
      ts: new Date().toISOString()
    };
    receipts.push(receipt);
    e.task = null;
    e.state = 'completed';
    logEvent('completion', receipt);
    // Auto-return to available after completion acknowledgment
    e.state = 'available';
    return { ok: true, receipt };
  }

  function getInbox() { return [...inbox]; }
  function getQueue() { return [...queue]; }
  function getReceipts() { return [...receipts]; }
  function getEventLog() { return [...eventLog]; }
  function listEmployees() {
    return [...employees.values()].map((e) => selectEmployee(e.id));
  }
  function getProject(id) { return projectRegistry.get(id) || null; }
  function listProjects() { return [...projectRegistry.values()]; }

  /** JenX executive command center actions */
  function executiveCommand(action, payload = {}) {
    logEvent('executive_command', { action, payload });
    switch (action) {
      case 'list_status':
        return { ok: true, employees: listEmployees(), queue: getQueue() };
      case 'assign':
        return assignTask(payload.employeeId, payload);
      case 'approve_receipt':
        return { ok: true, receiptId: payload.receiptId };
      default:
        return { ok: false, reason: 'unknown_action' };
    }
  }

  /** Cat — live production monitoring (local event log only) */
  function opsMonitorSnapshot() {
    const byState = {};
    for (const s of ACTIVITY_STATES) byState[s] = 0;
    for (const e of employees.values()) byState[e.state] = (byState[e.state] || 0) + 1;
    return {
      byState,
      queueLength: queue.length,
      inboxLength: inbox.length,
      receiptCount: receipts.length,
      recentEvents: eventLog.slice(-10)
    };
  }

  /** Ryan voice-command hooks → JINX task routing */
  function ryanVoiceCommand(utterance, opts = {}) {
    logEvent('ryan_voice', { utterance, opts });
    // Hook only — does not execute production mutations
    const routed = {
      to: 'JINX',
      utterance,
      suggested: null,
      execution_enabled: false
    };
    if (/status|monitor/i.test(utterance)) routed.suggested = 'ops_monitor';
    if (/assign|task/i.test(utterance)) routed.suggested = 'assign_task';
    if (/floor|elevator|go to/i.test(utterance)) routed.suggested = 'navigate_floor';
    return routed;
  }

  return {
    selectEmployee,
    setActivityState,
    assignTask,
    startWork,
    completeTask,
    getInbox,
    getQueue,
    getReceipts,
    getEventLog,
    listEmployees,
    getProject,
    listProjects,
    executiveCommand,
    opsMonitorSnapshot,
    ryanVoiceCommand,
    ACTIVITY_STATES,
    employees
  };
}
