/**
 * OPERATION NEURAL NEXUS — orchestration layer
 * Connects Living HQ production system to API + Drive dispatch + heartbeats + collaboration.
 */

import { createApiClient } from './apiClient.js';
import { createDriveDispatchBridge } from './driveDispatchBridge.js';
import { createLivingProductionSystem, ACTIVITY_STATES } from './livingProductionSystem.js';

/** 24 departmental workstation registry (aligned with DEPARTMENT_FLOOR_MAP) */
export const WORKSTATION_REGISTRY = [
  { id: 'ws_lobby_ops', department: 'Lobby & Studio Operations', floor: 0, projectIds: ['live_ops'] },
  { id: 'ws_guest', department: 'Guest Services', floor: 0, projectIds: ['live_ops'] },
  { id: 'ws_gate', department: 'Studio Gate & Security', floor: 0, projectIds: [] },
  { id: 'ws_research', department: 'Research & Asset Intelligence', floor: 1, projectIds: [] },
  { id: 'ws_licensing', department: 'Licensing & Provenance', floor: 1, projectIds: [] },
  { id: 'ws_vault', department: 'Vault & Catalog', floor: 1, projectIds: [] },
  { id: 'ws_animation', department: 'Animation & Character Production', floor: 2, projectIds: ['ryan_intelligence'] },
  { id: 'ws_rigging', department: 'Rigging & Facial Performance', floor: 2, projectIds: ['ryan_intelligence'] },
  { id: 'ws_continuity', department: 'Character Continuity', floor: 2, projectIds: ['ryan_intelligence'] },
  { id: 'ws_archives', department: 'Archives & Concierge', floor: 2, projectIds: [] },
  { id: 'ws_gaming', department: 'Gaming & Immersive Experiences', floor: 3, projectIds: ['detective_mystery_v1'] },
  { id: 'ws_detective', department: 'Detective & Narrative Games', floor: 3, projectIds: ['detective_mystery_v1'] },
  { id: 'ws_qa', department: 'Playtest & QA', floor: 3, projectIds: ['detective_mystery_v1'] },
  { id: 'ws_media', department: 'Media Intelligence', floor: 3, projectIds: [] },
  { id: 'ws_audience', department: 'Audience Engagement', floor: 3, projectIds: [] },
  { id: 'ws_eng', department: 'Engineering & Infrastructure', floor: 4, projectIds: [] },
  { id: 'ws_cloud', department: 'Cloud & GPU Orchestration', floor: 4, projectIds: [] },
  { id: 'ws_comms', department: 'Communications (Orion)', floor: 4, projectIds: [] },
  { id: 'ws_command', department: 'Central Command & Production', floor: 5, projectIds: ['studio_integration'] },
  { id: 'ws_integration', department: 'Integration Engineering', floor: 5, projectIds: ['studio_integration'] },
  { id: 'ws_pipeline', department: 'Production Pipeline', floor: 5, projectIds: ['studio_integration'] },
  { id: 'ws_penthouse', department: 'Executive Penthouse', floor: 6, projectIds: [] },
  { id: 'ws_founder', department: 'Founder Office', floor: 6, projectIds: [] },
  { id: 'ws_animals', department: 'Animal Actors Liaison', floor: 0, projectIds: [] }
];

export function createNeuralNexus(options = {}) {
  const api = createApiClient(options.api || {});
  const living = createLivingProductionSystem();
  const drive = createDriveDispatchBridge(api);

  const heartbeats = new Map(); // workerId → { ts, jobProgress, health }
  const conversations = [];
  const handoffs = [];

  // --- Heartbeats (Cat monitoring) ---
  function recordHeartbeat(workerId, { jobProgress = 0, health = 'ok', service = 'worker' } = {}) {
    const hb = { workerId, jobProgress, health, service, ts: Date.now() };
    heartbeats.set(workerId, hb);
    return hb;
  }

  function getServiceHealth() {
    const now = Date.now();
    const workers = [...heartbeats.values()].map((h) => ({
      ...h,
      stale: now - h.ts > 30000
    }));
    const healthy = workers.filter((w) => w.health === 'ok' && !w.stale).length;
    return {
      workers,
      healthy,
      total: workers.length,
      api: api.getStatus(),
      living: living.opsMonitorSnapshot()
    };
  }

  // --- Collaboration ---
  function sendMessage({ from, to, text, department }) {
    const msg = { id: `msg_${Date.now()}`, from, to, text, department, ts: new Date().toISOString() };
    conversations.push(msg);
    return msg;
  }

  function handoffTask({ fromEmployeeId, toEmployeeId, task, projectId }) {
    const h = {
      id: `ho_${Date.now()}`,
      fromEmployeeId,
      toEmployeeId,
      task,
      projectId,
      ts: new Date().toISOString()
    };
    handoffs.push(h);
    living.assignTask(toEmployeeId, { projectId, task, from: fromEmployeeId });
    return h;
  }

  function getConversations(filter = {}) {
    return conversations.filter((m) => {
      if (filter.department && m.department !== filter.department) return false;
      if (filter.employee && m.from !== filter.employee && m.to !== filter.employee) return false;
      return true;
    });
  }

  // --- Ryan → JINX router (authorized path, dry-run safe) ---
  function ryanToJinx(utterance) {
    const routed = living.ryanVoiceCommand(utterance);
    routed.router = 'JINX_AUTHORIZED_TASK_ROUTER';
    routed.execution_enabled = options.executionEnabled === true;
    return routed;
  }

  // --- Workstation → project registry ---
  function getWorkstation(id) {
    const ws = WORKSTATION_REGISTRY.find((w) => w.id === id);
    if (!ws) return null;
    const projects = ws.projectIds.map((pid) => living.getProject(pid)).filter(Boolean);
    return { ...ws, projects };
  }

  function listWorkstations() {
    return WORKSTATION_REGISTRY.map((w) => getWorkstation(w.id));
  }

  // --- Dispatch sync cycle ---
  async function syncDispatch() {
    const pulled = await drive.pullAssignments();
    const applied = [];
    for (const a of pulled.assignments || []) {
      if (a.employee_id || a.employeeId) {
        const r = living.assignTask(a.employee_id || a.employeeId, {
          projectId: a.project_id || a.projectId,
          task: a.task || a.title,
          from: 'AI_Dispatch'
        });
        applied.push(r);
      }
    }
    return { pulled, applied };
  }

  async function completeAndReceipt(employeeId, result) {
    const c = living.completeTask(employeeId, result);
    if (c.ok) {
      const sub = await drive.submitReceipt(c.receipt);
      return { completion: c, submit: sub };
    }
    return { completion: c };
  }

  return {
    api,
    living,
    drive,
    recordHeartbeat,
    getServiceHealth,
    sendMessage,
    handoffTask,
    getConversations,
    getHandoffs: () => [...handoffs],
    ryanToJinx,
    getWorkstation,
    listWorkstations,
    syncDispatch,
    completeAndReceipt,
    WORKSTATION_REGISTRY,
    ACTIVITY_STATES
  };
}
