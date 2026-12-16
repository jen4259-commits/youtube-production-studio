/**
 * Employee activity + workstation interface (data layer for HQ UI)
 * Connects living production states to Floor 3 / Neural workstations.
 */

export function createActivityWorkstationUI(nexus) {
  function snapshot() {
    const employees = nexus.living.listEmployees();
    const workstations = nexus.listWorkstations();
    const health = nexus.getServiceHealth();
    return {
      employees: employees.map((e) => ({
        id: e.id,
        name: e.name,
        department: e.department,
        state: e.state,
        project: e.project,
        task: e.task,
        floor: e.floor
      })),
      workstations: workstations.map((w) => ({
        id: w.id,
        department: w.department,
        floor: w.floor,
        projectCount: w.projects?.length || 0,
        projects: (w.projects || []).map((p) => p.id)
      })),
      queueLength: health.living?.queueLength ?? 0,
      byState: health.living?.byState ?? {}
    };
  }

  function assignToWorkstation(employeeId, workstationId, task) {
    const ws = nexus.getWorkstation(workstationId);
    if (!ws) return { ok: false, reason: 'unknown_workstation' };
    const projectId = ws.projects?.[0]?.id || null;
    return nexus.living.assignTask(employeeId, { projectId, task: task || `work:${workstationId}`, from: 'workstation_ui' });
  }

  return { snapshot, assignToWorkstation };
}
