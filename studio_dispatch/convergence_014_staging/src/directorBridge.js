/**
 * Connects Noctis-0 ryan_intelligence_engine (director / Ryan Awakening)
 * Consumes expression + gesture + command payloads; never mutates production.
 */

export function createDirectorBridge(ryan, voiceLock, options = {}) {
  let engine = null;
  let lastPayload = null;

  /**
   * Attach a pre-loaded intelligence engine module (ESM) if available.
   * Expected shape: { parse(input), getExpression(), getGesture(), ... }
   */
  function attachEngine(mod) {
    engine = mod;
    return !!engine;
  }

  /**
   * Apply a director payload:
   * { expression?: {mouthSmileLeft:0.5,...}, gesture?: "RYAN_GEST_WELCOME_01", speak?: false }
   */
  function applyPayload(payload = {}) {
    lastPayload = payload;
    if (payload.expression && ryan?.applyExpression) {
      ryan.applyExpression(payload.expression);
    }
    if (payload.gesture && ryan?.playGesture) {
      ryan.playGesture(payload.gesture);
    }
    if (payload.speak && voiceLock?.playApproved) {
      // Only plays approved master; never substitutes
      voiceLock.playApproved();
    }
    if (payload.lipSyncFrame && ryan?.applyLipSyncFrame) {
      ryan.applyLipSyncFrame(payload.lipSyncFrame);
    }
    return true;
  }

  /**
   * Dry-run command path (execution_enabled defaults false)
   */
  function handleCommand(cmd, executionEnabled = false) {
    if (!executionEnabled) {
      console.info('[Director] dry-run command:', cmd);
      return { ok: true, dryRun: true, cmd };
    }
    console.info('[Director] execution not enabled in this prototype');
    return { ok: false, dryRun: false, reason: 'execution_enabled=false' };
  }

  return {
    attachEngine,
    applyPayload,
    handleCommand,
    getLastPayload: () => lastPayload
  };
}
