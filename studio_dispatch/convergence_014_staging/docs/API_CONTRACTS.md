# OPERATION FIRST CONTACT — API Contracts for Orion & JINX

**Status:** Integration readiness specification
**Auth:** Bearer token via `Authorization` header. Client never stores secrets in repo. Token injected at runtime by Orion infrastructure (`api.setAuth(token)`).

**Actual vs simulated:** Endpoints below are the **contract** Orion/JINX backend must implement. Until the backend is live, the client queues mutating calls offline and marks responses `offline: true`. No fabricated production telemetry.

## Base URL
- Staging (Lightning AI): inject `VITE_API_BASE` or `options.baseUrl`
- Default: same-origin / empty string (relative)

## Authentication
| Item | Requirement |
|------|-------------|
| Header | `Authorization: Bearer <token>` |
| Expired token | HTTP 401 → client sets `connected=false`, does not retry with same token, surfaces `lastError` |
| Missing token | Mutating calls still attempted only if backend allows anonymous dry-run; otherwise 401 |

## REST Endpoints

### `GET /api/dispatch/assignments`
Returns pending assignments from AI_Dispatch mirror.

**Response 200**
```json
{
  "items": [
    {
      "assignment_id": "string",
      "employee_id": "emp_vesper",
      "project_id": "detective_mystery_v1",
      "task": "string",
      "title": "string",
      "status": "pending"
    }
  ]
}
```

### `POST /api/dispatch/acknowledge`
```json
{
  "assignment_id": "string",
  "employee_id": "string",
  "status": "acknowledged",
  "ts": "ISO-8601",
  "folder_route": "inProgress"
}
```
**Response 200:** `{ "ok": true, "id": "string" }`

### `POST /api/dispatch/receipts`
```json
{
  "id": "rcpt_...",
  "employeeId": "string",
  "project": "string",
  "task": "string",
  "result": {},
  "ts": "ISO-8601",
  "folder_route": "completed"
}
```
**Duplicate:** Client rejects same `id` locally; server should return 409 Conflict.

### `GET /api/health`
```json
{ "status": "ok", "service": "crush3d-api", "ts": "ISO-8601" }
```

### `GET /api/projects`
List project registry entries.

### `POST /api/ryan/command` (restricted)
See restricted Ryan command section. Requires scope `ryan:command:readonly` for first E2E test.

## Event stream

### `GET /api/events/stream` (Server-Sent Events)
Events (JSON in `data:`):
```json
{ "type": "assignment", "payload": { } }
{ "type": "heartbeat", "workerId": "string", "jobProgress": 0.0, "health": "ok" }
{ "type": "receipt_accepted", "id": "string" }
{ "type": "connection", "status": "open|error" }
```

## AI_Dispatch folder compatibility (verified IDs)
| Role | Folder ID |
|------|-----------|
| Dispatch root | `dispatch` |
| Assignments | `assignments` |
| In Progress | `inProgress` |
| Completed | `completed` |

## Restricted Ryan command (first E2E)
**Method:** `POST /api/ryan/command`
**Scope:** read-only status query only for first genuine test.

Request:
```json
{
  "utterance": "status",
  "mode": "readonly",
  "execution_enabled": false
}
```
Response:
```json
{
  "ok": true,
  "routed_to": "JINX",
  "execution_enabled": false,
  "snapshot": { "byState": {}, "queueLength": 0 }
}
```
Any utterance that would mutate production must be rejected while `execution_enabled` is false.

## Error contracts
| Code | Meaning |
|------|---------|
| 401 | Auth expired/missing |
| 409 | Duplicate receipt/assignment |
| 503 | Service unavailable — client queues offline |
| Network error | Client queues mutating ops; flush on reconnect |

Dispatch requests use logical folder routes. The authenticated backend resolves them to its private folder IDs; never ship those IDs in browser code or examples.
