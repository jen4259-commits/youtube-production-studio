/**
 * CrUsH-3D Floor 2 <-> ToonForge Animation Workspace Bridge
 * Branch: feature/noctis-worldbuilder-015
 *
 * Integrates ToonForge (netflix_studio_engine/TOONFORGE_100_PILLARS_SPEC.json)
 * into Floor 2 (Animation & Character Production) WITHOUT rebuilding ToonForge.
 * Enforces $0 paid cloud spend, Ryan voice-lock (Orus), and fail-closed Ryan
 * appearance block on render/export jobs while distinguishing LIVE vs SIMULATED.
 */

export const TOONFORGE_CONTRACT = Object.freeze({
  specName: 'TOONFORGE_100_PILLARS_AND_BRIDGE_SPEC',
  version: '1.0.0',
  totalPillars: 100,
  endpointCount: 25,
  renderMode: 'local_apple_silicon_metal_blender_and_ffmpeg',
  paidCloudSpendUsd: 0.0,
  plugins: ['batch_mixamo_to_glb.py', 'render_cinema_shot.py', 'sample_studio_plugin.py'],
  endpoints: {
    health: 'GET /api/health',
    manifest: 'GET /api/manifest',
    lipsync: 'POST /api/audio/lipsync',
    videoAssemble: 'POST /api/video/assemble',
    queueList: 'GET /api/queue',
    queueEnqueue: 'POST /api/queue/enqueue',
    pluginsList: 'GET /api/plugins',
    pluginRun: 'POST /api/plugins/{plugin_id}/run',
    telemetry: 'GET /api/telemetry',
    ws: 'WEBSOCKET /ws',
  },
});

export function createToonForgeWorkspaceBridge(apiClient = null, options = {}) {
  // The injected client owns the origin and any path prefix. Passing a full
  // URL below would concatenate it with the client's configured base URL.
  const baseUrl = apiClient?.getBaseUrl?.() ?? options.baseUrl ?? null;
  const localQueue = [];

  async function checkBridgeHealth() {
    if (!apiClient || typeof apiClient.get !== 'function') {
      return {
        connected: false,
        activityMode: 'SIMULATED_OFFLINE_QUEUE',
        baseUrl,
        paidCloudSpendUsd: TOONFORGE_CONTRACT.paidCloudSpendUsd,
        reason: 'No live ToonForge bridge client attached (staging headless mode).',
      };
    }
    try {
      const res = await apiClient.get('/api/health');
      return {
        connected: true,
        activityMode: 'LIVE_BRIDGE',
        baseUrl,
        paidCloudSpendUsd: TOONFORGE_CONTRACT.paidCloudSpendUsd,
        health: res,
      };
    } catch (err) {
      return {
        connected: false,
        activityMode: 'SIMULATED_OFFLINE_QUEUE',
        baseUrl,
        paidCloudSpendUsd: TOONFORGE_CONTRACT.paidCloudSpendUsd,
        error: err.message,
      };
    }
  }

  function validateJobGovernance(job) {
    const assetName = String(job.characterAsset || '');
    if (/ryan_approved\.glb/i.test(assetName)) {
      return {
        allowed: false,
        code: 'BLOCKED_APPEARANCE_APPROVAL_REQUIRED',
        reason: 'Cannot queue ToonForge render for Ryan_Approved.glb until JenX approves Ryan appearance.',
        studioOperational: true,
      };
    }
    if (job.characterId === 'emp_ryan' && job.voiceProfile && job.voiceProfile !== 'CRUSH3D-RYAN-VOICE-ORUS-V1') {
      return {
        allowed: false,
        code: 'BLOCKED_RYAN_VOICE_SUBSTITUTION',
        reason: 'Ryan voice is locked to CRUSH3D-RYAN-VOICE-ORUS-V1 (Orus).',
        studioOperational: true,
      };
    }
    if (Number(job.paidCloudSpendUsd || 0) > 0) {
      return {
        allowed: false,
        code: 'BLOCKED_PAID_CLOUD_SPEND',
        reason: 'Paid cloud spend is prohibited without JenX approval.',
        studioOperational: true,
      };
    }
    return { allowed: true, code: 'GOVERNANCE_OK', studioOperational: true };
  }

  async function enqueueWorkspaceJob(job) {
    const gov = validateJobGovernance(job);
    if (!gov.allowed) return { ok: false, ...gov };

    const record = {
      jobId: job.jobId || `tf_job_${localQueue.length + 1}`,
      floorId: 2,
      workspace: 'ToonForge_Floor2',
      plugin: job.plugin || 'render_cinema_shot.py',
      characterAsset: job.characterAsset || 'STANDIN_NOT_RYAN_BROWSER_OPT.glb',
      voiceProfile: job.voiceProfile || 'CRUSH3D-RYAN-VOICE-ORUS-V1',
      paidCloudSpendUsd: 0.0,
      createdUtc: new Date().toISOString(),
    };

    if (apiClient && typeof apiClient.post === 'function') {
      try {
        const res = await apiClient.post('/api/queue/enqueue', record);
        return { ok: true, activityMode: 'LIVE_BRIDGE', job: record, response: res };
      } catch (err) {
        localQueue.push({ ...record, activityMode: 'SIMULATED_OFFLINE_QUEUE', lastError: err.message });
        return { ok: true, queuedOffline: true, activityMode: 'SIMULATED_OFFLINE_QUEUE', job: record };
      }
    }

    localQueue.push({ ...record, activityMode: 'SIMULATED_OFFLINE_QUEUE' });
    return { ok: true, queuedOffline: true, activityMode: 'SIMULATED_OFFLINE_QUEUE', job: record };
  }

  return {
    contract: TOONFORGE_CONTRACT,
    checkBridgeHealth,
    validateJobGovernance,
    enqueueWorkspaceJob,
    getQueuedJobs: () => [...localQueue],
  };
}
