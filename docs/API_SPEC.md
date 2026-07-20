# API Spec

Base URL: `/api/v1` · Auth: `Authorization: Bearer <access_token>` · Errors: `{ "error": { "code", "message", "details" } }` · Full OpenAPI at `/docs`.

## Auth `/auth`
| Method | Path | Notes |
|--------|------|-------|
| POST | `/register` | New org + lead, **or** engineer joining existing org (returns `pending: true`, no tokens) |
| POST | `/login` | Locked out after 5 failed attempts (15 min) |
| POST | `/refresh` | Rotates the refresh token |
| POST | `/logout` | Revokes current session |
| GET | `/me` · `/me/permissions` | Current user + effective permissions |
| GET/DELETE | `/sessions` | List / revoke sessions |
| POST | `/password-reset/request` · `/confirm` | |

## Documents `/documents`
Upload (`multipart`, auto-extracts inline), list, get, `/{id}/analyze` (entities → graph), `/{id}/pages`, `/{id}/download` (streams bytes), delete (engineers: own docs only). Visibility: lead uploads = public, engineer = private.

## Equipment `/equipment`
CRUD. Delete requires `equipment.delete` (lead). Status: `operational | degraded | offline | decommissioned`.

## Maintenance `/maintenance`
`/work-orders` CRUD + `/{id}/transition` (state machine: draft → … → closed), `/{id}/assign`, `/analytics` (MTTR, cost, completion). Completing a corrective/emergency WO restores its equipment and re-runs compliance.

## Compliance `/compliance`
`/rules` CRUD, `/evaluate` (runs engine; auto-closes cleared violations, syncs lanes with WO progress), `/violations` list/get/assign/transition/delete, `/analytics` (score, per-minute trend).

## Graph `/graph`
`POST /sync` (rebuild projection: doc entities + live WOs/failures/technicians/violations), `GET /` (overview), `GET /node/{id}` (neighborhood).

## Others
`/chat/kira/stream` (SSE copilot) · `/analytics/dashboard` + `/export` (CSV) · `/reports/{kind}` (PDF) · `/admin` (roles, users, audit, join-request approval, `/organizations/{id}/reset`) · `/projects`, `/plants`, `/settings`, `/search`, `/retrieval`, `/knowledge`.
