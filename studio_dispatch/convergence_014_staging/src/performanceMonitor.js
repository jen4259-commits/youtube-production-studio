/**
 * Real-time performance monitoring + automatic memory budget warnings
 */

export function createPerformanceMonitor(renderer, scene) {
  let frames = 0;
  let last = performance.now();
  let fps = 0;
  let drawCalls = 0;

  const budget = {
    maxGeometries: 800,
    maxTextures: 120,
    warnMemoryMB: 900
  };

  function update(dt) {
    frames++;
    const now = performance.now();
    if (now - last >= 1000) {
      fps = Math.round((frames * 1000) / (now - last));
      frames = 0;
      last = now;

      const info = renderer.info;
      drawCalls = info.render?.calls ?? 0;

      // Push to ghost-glass UI if available
      if (window.CrUsH3D?.ui?.drawStatus) {
        window.CrUsH3D.ui.drawStatus({
          backend: window.CrUsH3D.backend,
          fps,
          drawCalls,
          geometries: info.memory?.geometries ?? 0,
          textures: info.memory?.textures ?? 0
        });
      }

      // Budget warnings (console only — non-blocking)
      if ((info.memory?.geometries ?? 0) > budget.maxGeometries) {
        console.warn('[Perf] Geometry budget exceeded');
      }
    }
  }

  return {
    update,
    getFps: () => fps,
    getDrawCalls: () => drawCalls,
    budget
  };
}
