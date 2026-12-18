/**
 * Shared API client — Neural Nexus
 * Authenticated event-stream ready. Offline queue + reconnect.
 * Does not expose credentials. Uses placeholder auth header injection point only.
 */

const DEFAULT_BASE = ''; // relative or injected by Orion infrastructure

export function createApiClient(options = {}) {
  const state = {
    baseUrl: (options.baseUrl || DEFAULT_BASE).replace(/\/+$/, ''),
    authToken: null, // set via setAuth — never logged
    connected: false,
    offlineQueue: [],
    lastError: null,
    eventHandlers: new Map(),
    reconnectAttempts: 0,
    maxReconnect: 8,
    eventSource: null
  };

  function setAuth(token) {
    state.authToken = token || null;
  }

  function headers() {
    const h = { 'Content-Type': 'application/json', Accept: 'application/json' };
    if (state.authToken) h['Authorization'] = `Bearer ${state.authToken}`;
    return h;
  }

  async function request(method, path, body) {
    const url = `${state.baseUrl}${path}`;
    try {
      const res = await fetch(url, {
        method,
        headers: headers(),
        body: body != null ? JSON.stringify(body) : undefined
      });
      if (!res.ok) {
        const text = await res.text().catch(() => '');
        throw new Error(`HTTP ${res.status} ${text.slice(0, 200)}`);
      }
      state.connected = true;
      state.reconnectAttempts = 0;
      const ct = res.headers.get('content-type') || '';
      if (ct.includes('application/json')) return await res.json();
      return await res.text();
    } catch (err) {
      state.lastError = err.message;
      state.connected = false;
      // Enqueue mutating ops for offline recovery
      if (method !== 'GET' && method !== 'HEAD') {
        state.offlineQueue.push({ method, path, body, ts: Date.now() });
      }
      throw err;
    }
  }

  async function flushOfflineQueue() {
    const q = [...state.offlineQueue];
    state.offlineQueue = [];
    const results = [];
    for (const item of q) {
      try {
        const data = await request(item.method, item.path, item.body);
        results.push({ ok: true, item, data });
      } catch (e) {
        state.offlineQueue.push(item);
        results.push({ ok: false, item, error: e.message });
        break;
      }
    }
    return results;
  }

  function connectEventStream(path = '/api/events/stream') {
    if (typeof EventSource === 'undefined') {
      state.lastError = 'EventSource not available';
      return null;
    }
    try {
      if (state.eventSource) state.eventSource.close();
      if (state.authToken) {
        state.eventSource = null;
        state.lastError = 'Authenticated streaming needs a server-side session.';
        return null;
      }
      const url = `${state.baseUrl}${path}`;
      const es = new EventSource(url);
      state.eventSource = es;
      es.onopen = () => {
        state.connected = true;
        state.reconnectAttempts = 0;
        emit('connection', { status: 'open' });
        flushOfflineQueue().catch(() => {});
      };
      es.onmessage = (msg) => {
        try {
          const data = JSON.parse(msg.data);
          emit('event', data);
          if (data?.type) emit(data.type, data);
        } catch {
          emit('event', { raw: msg.data });
        }
      };
      es.onerror = () => {
        state.connected = false;
        emit('connection', { status: 'error' });
        es.close();
        scheduleReconnect(path);
      };
      return es;
    } catch (e) {
      state.lastError = e.message;
      return null;
    }
  }

  function scheduleReconnect(path) {
    if (state.reconnectAttempts >= state.maxReconnect) return;
    state.reconnectAttempts += 1;
    const delay = Math.min(30000, 500 * 2 ** state.reconnectAttempts);
    setTimeout(() => connectEventStream(path), delay);
  }

  function on(event, fn) {
    if (!state.eventHandlers.has(event)) state.eventHandlers.set(event, new Set());
    state.eventHandlers.get(event).add(fn);
    return () => state.eventHandlers.get(event)?.delete(fn);
  }

  function emit(event, data) {
    state.eventHandlers.get(event)?.forEach((fn) => {
      try { fn(data); } catch (_) {}
    });
  }

  function getStatus() {
    return {
      connected: state.connected,
      offlineQueueLength: state.offlineQueue.length,
      reconnectAttempts: state.reconnectAttempts,
      lastError: state.lastError,
      hasAuth: !!state.authToken
    };
  }

  return {
    setAuth,
    request,
    getBaseUrl: () => state.baseUrl,
    get: (path) => request('GET', path),
    post: (path, body) => request('POST', path, body),
    flushOfflineQueue,
    connectEventStream,
    on,
    getStatus,
    // test helper
    _enqueueOffline: (item) => state.offlineQueue.push(item),
    _getOfflineQueue: () => [...state.offlineQueue]
  };
}
