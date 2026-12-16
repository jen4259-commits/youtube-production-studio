/**
 * Integrates Noctis-0 Ryan Voice Lock package.
 * automatic_voice_substitution remains false.
 * Plays approved master only when explicitly cleared.
 */

export function createVoiceLockBridge(config = {}) {
  const state = {
    locked: true,
    automaticSubstitution: false,
    masterUrl: config.masterUrl || null, // RYAN_APPROVED_VOICE_MASTER.wav
    audio: null,
    lastError: null
  };

  function loadMaster(url) {
    state.masterUrl = url || state.masterUrl;
    if (!state.masterUrl) {
      state.lastError = 'No master voice URL';
      return false;
    }
    try {
      state.audio = new Audio(state.masterUrl);
      state.audio.preload = 'auto';
      state.lastError = null;
      return true;
    } catch (e) {
      state.lastError = e.message;
      return false;
    }
  }

  function playApproved(opts = {}) {
    if (!state.audio) return false;
    if (state.automaticSubstitution) {
      console.warn('[VoiceLock] automatic substitution is disabled by contract');
      return false;
    }
    state.audio.currentTime = opts.offset || 0;
    return state.audio.play().then(() => true).catch((e) => {
      state.lastError = e.message;
      return false;
    });
  }

  function stop() {
    if (state.audio) {
      state.audio.pause();
      state.audio.currentTime = 0;
    }
  }

  return {
    loadMaster,
    playApproved,
    stop,
    isLocked: () => state.locked,
    getState: () => ({ ...state, audio: !!state.audio })
  };
}
