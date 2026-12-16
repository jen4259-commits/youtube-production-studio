/**
 * Restricted read-only Ryan command for first genuine E2E test.
 * execution_enabled is always false in this module.
 */

export function createRyanReadonlyCommand(nexus) {
  const ALLOWED = new Set(['status', 'monitor', 'health', 'queue', 'help']);

  function parseUtterance(utterance = '') {
    const u = String(utterance).trim().toLowerCase();
    if (!u) return 'help';
    for (const a of ALLOWED) {
      if (u.includes(a)) return a;
    }
    return 'rejected';
  }

  function execute(utterance) {
    const intent = parseUtterance(utterance);
    const base = {
      ok: intent !== 'rejected',
      mode: 'readonly',
      execution_enabled: false,
      routed_to: 'JINX',
      utterance,
      intent
    };
    if (intent === 'rejected') {
      return {
        ...base,
        message: 'Read-only Ryan command: only status/monitor/health/queue/help allowed for first E2E.'
      };
    }
    if (intent === 'help') {
      return { ...base, message: 'Allowed: status, monitor, health, queue, help' };
    }
    if (intent === 'status' || intent === 'monitor' || intent === 'health') {
      return { ...base, snapshot: nexus.getServiceHealth() };
    }
    if (intent === 'queue') {
      return {
        ...base,
        queue: nexus.living.getQueue(),
        inbox: nexus.living.getInbox()
      };
    }
    return base;
  }

  return { execute, ALLOWED, parseUtterance };
}
