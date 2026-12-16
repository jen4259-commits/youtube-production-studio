/**
 * Local persistence across restarts (localStorage when available; memory fallback)
 */

const KEY = 'crush3d_first_contact_v1';

export function createPersistence() {
  const memory = { assignments: [], receipts: [], seenIds: [] };

  function storage() {
    try {
      if (typeof localStorage !== 'undefined') return localStorage;
    } catch (_) {}
    return null;
  }

  function load() {
    const s = storage();
    if (!s) return { ...memory };
    try {
      const raw = s.getItem(KEY);
      if (!raw) return { ...memory };
      return { ...memory, ...JSON.parse(raw) };
    } catch {
      return { ...memory };
    }
  }

  function save(state) {
    const s = storage();
    const payload = JSON.stringify({
      assignments: state.assignments || [],
      receipts: state.receipts || [],
      seenIds: state.seenIds || [],
      savedAt: new Date().toISOString()
    });
    if (s) {
      try { s.setItem(KEY, payload); } catch (_) {}
    }
    Object.assign(memory, JSON.parse(payload));
    return true;
  }

  function clear() {
    const s = storage();
    if (s) try { s.removeItem(KEY); } catch (_) {}
    memory.assignments = [];
    memory.receipts = [];
    memory.seenIds = [];
  }

  return { load, save, clear, KEY };
}
