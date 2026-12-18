# First Contact — Installation & Rollback

## Dependencies
- Node.js >= 18
- `three` ^0.180.0 (see package.json)
- `vite` ^6 (dev server)

```bash
cd Operation_First_Contact
npm install
npm run dev          # browser HQ
node scripts/run_integration_tests.mjs
```

## Staging (Lightning AI)
1. Set secrets: `LIGHTNING_API_BASE`, `AUTH_TOKEN` (never commit)
2. Use `config/staging.lightning.json` as template
3. `execution_enabled: false` until JINX clearance
4. Ryan first E2E: readonly command only (`createRyanReadonlyCommand`)

## Rollback
1. Redeploy previous `Operation_First_Contact_Vesper.zip` (or prior HQ ZIP)
2. Clear client state: `localStorage.removeItem('crush3d_first_contact_v1')`
3. Confirm `execution_enabled` remains false

## What is actual vs not
- **Actual in this package:** local HQ, floors, anchors, detective game, living production state machine, offline queue, duplicate prevention, contracts
- **Requires Orion backend:** live `/api/*` routes, SSE stream, real Drive writes
- **Requires JINX clearance:** any `execution_enabled: true` mutation
