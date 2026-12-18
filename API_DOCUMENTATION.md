# API documentation

Contract for Nexora HTTP API **v1**. Base URL: `https://{host}/api/v1`. **Running server:** OpenAPI at `/docs` and `/openapi.json` is authoritative where this file lags. Organization routes use path parameter `{organization_id}`; nested resources (`/projects`, `/tasks`) require `X-Organization-Id` and active membership.

## Conventions

### Headers

| Header | Required | Description |
| --- | --- | --- |
| `Authorization` | Yes (except public routes) | `Bearer {access_jwt}` |
| `X-Organization-Id` | Tenant routes | Organization UUID |
| `X-Organization-Slug` | Optional | Resolved to id after membership check |
| `X-Request-ID` | Optional | Client trace id; server generates if absent |
| `X-Correlation-ID` | Optional | Propagated for distributed tracing |
| `Idempotency-Key` | Selected POSTs | UUID or client-generated unique string |
| `Content-Type` | Bodies | `application/json` |

### Response envelope

Success responses return resource JSON or list wrappers:

```json
{
  "data": { },
  "meta": { }
}
```

Lists include pagination meta:

```json
{
  "data": [],
  "meta": {
    "limit": 20,
    "offset": 0,
    "total": 150
  }
}
```

Cursor lists:

```json
{
  "data": [],
  "meta": {
    "next_cursor": "eyJjcmVhdGVkX2F0Ijoi...",
    "has_more": true
  }
}
```

### Errors (RFC 7807-style)

`Content-Type: application/problem+json`

```json
{
  "type": "https://nexora.example/problems/validation-error",
  "title": "Validation Error",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/api/v1/tasks",
  "request_id": "req_01H...",
  "errors": [
    { "field": "title", "message": "Field required" }
  ]
}
```

Common status codes: `400`, `401`, `403`, `404`, `409`, `422`, `423` (locked), `429`, `503`.

### Pagination and filtering

- **Offset:** `limit` (max 100), `offset` — admin and stable lists.
- **Cursor:** `cursor`, `limit` — notifications, activity feeds, task boards.
- **Sort:** `sort=created_at`, `order=desc` (allowlisted fields per resource).
- **Filter:** resource-specific (`status`, `assignee_id`, `q` search).

### Idempotency

Required on:

- `POST /organizations/{id}/invitations`
- `POST /billing/checkout`
- `POST /projects/{id}/tasks`

Server stores `(organization_id, user_id, Idempotency-Key)` and returns cached response on replay.

### Versioning

URL path versioning (`/api/v1`). Breaking changes require v2; additive changes allowed in v1.

---

## Health

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/health/live` | No | Process alive |
| GET | `/health/ready` | No | DB + Redis reachable |

---

## Authentication

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/auth/register` | No | Create user |
| POST | `/auth/verify-email` | No | Verify email token |
| POST | `/auth/login` | No | Email/password login |
| POST | `/auth/refresh` | Refresh cookie/body | Rotate tokens |
| POST | `/auth/logout` | Bearer | End current session |
| POST | `/auth/logout-all` | Bearer | End all sessions |
| POST | `/auth/password/forgot` | No | Request reset email |
| POST | `/auth/password/reset` | No | Reset with token |
| POST | `/auth/password/change` | Bearer | Change password |
| GET | `/auth/oauth/{provider}/authorize` | No | Start OAuth (google, microsoft) |
| GET | `/auth/oauth/{provider}/callback` | No | OAuth callback |
| POST | `/auth/mfa/enroll` | Bearer | Start MFA setup |
| POST | `/auth/mfa/verify` | Bearer / challenge | Verify TOTP |
| POST | `/auth/mfa/disable` | Bearer | Disable MFA |

**Register body:** `email`, `password`, `display_name`

**Login response:** `access_token`, `token_type`, `expires_in`; refresh via `Set-Cookie` or `refresh_token` field.

---

## Users

| Method | Path | Tenant | Description |
| --- | --- | --- | --- |
| GET | `/users/me` | No | Current user profile |
| PATCH | `/users/me` | No | Update profile |
| GET | `/users/me/sessions` | No | List sessions |
| DELETE | `/users/me/sessions/{session_id}` | No | Revoke session |
| GET | `/users/me/organizations` | No | Orgs user belongs to |

---

## Organizations

| Method | Path | Tenant | Permission (indicative) | Description |
| --- | --- | --- | --- | --- |
| POST | `/organizations` | No | — | Create org |
| GET | `/organizations` | No | — | List my orgs |
| GET | `/organizations/current` | Yes | `organization:read` | Org from header |
| PATCH | `/organizations/current` | Yes | `organization:update` | Update settings |
| GET | `/organizations/current/members` | Yes | `organization:manage_members` | List members |
| PATCH | `/organizations/current/members/{user_id}` | Yes | `organization:manage_members` | Update roles/status |
| DELETE | `/organizations/current/members/{user_id}` | Yes | `organization:manage_members` | Remove member |
| POST | `/organizations/current/invitations` | Yes | `organization:manage_members` | Invite by email |
| GET | `/organizations/current/invitations` | Yes | `organization:manage_members` | List pending |
| DELETE | `/organizations/current/invitations/{id}` | Yes | `organization:manage_members` | Revoke invite |
| POST | `/invitations/accept` | Bearer | — | Accept token (body: `token`) |

---

## Teams

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| GET | `/teams` | `team:read` | List teams |
| POST | `/teams` | `team:create` | Create team |
| GET | `/teams/{team_id}` | `team:read` | Get team |
| PATCH | `/teams/{team_id}` | `team:update` | Update team |
| DELETE | `/teams/{team_id}` | `team:delete` | Delete team |
| GET | `/teams/{team_id}/members` | `team:read` | List members |
| PUT | `/teams/{team_id}/members/{user_id}` | `team:manage_members` | Add/update member |
| DELETE | `/teams/{team_id}/members/{user_id}` | `team:manage_members` | Remove member |

---

## Projects

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| GET | `/projects` | `project:read` | List (filter, sort) |
| POST | `/projects` | `project:create` | Create |
| GET | `/projects/{project_id}` | `project:read` | Get |
| PATCH | `/projects/{project_id}` | `project:update` | Update |
| POST | `/projects/{project_id}/archive` | `project:update` | Archive |
| GET | `/projects/{project_id}/teams` | `project:read` | Linked teams |
| PUT | `/projects/{project_id}/teams/{team_id}` | `project:update` | Link team |

---

## Workflows

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| GET | `/workflows` | `workflow:read` | List templates |
| POST | `/workflows` | `workflow:create` | Create workflow |
| GET | `/workflows/{workflow_id}` | `workflow:read` | Get with states |
| PATCH | `/workflows/{workflow_id}` | `workflow:update` | Update |
| POST | `/workflows/{workflow_id}/states` | `workflow:update` | Add state |
| POST | `/workflows/{workflow_id}/transitions` | `workflow:update` | Add transition |

---

## Tasks

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| GET | `/tasks` | `task:read` | Org-wide or `?project_id=` |
| POST | `/projects/{project_id}/tasks` | `task:create` | Create (idempotent) |
| GET | `/tasks/{task_id}` | `task:read` | Get |
| PATCH | `/tasks/{task_id}` | `task:update` | Update fields |
| DELETE | `/tasks/{task_id}` | `task:delete` | Soft delete |
| POST | `/tasks/{task_id}/assign` | `task:assign` | Set assignee |
| POST | `/tasks/{task_id}/transition` | `task:transition` | Body: `to_state_id` |
| GET | `/tasks/{task_id}/labels` | `task:read` | List labels |
| PUT | `/tasks/{task_id}/labels` | `task:update` | Set labels |

---

## Comments

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| GET | `/tasks/{task_id}/comments` | `task:read` | Thread |
| POST | `/tasks/{task_id}/comments` | `task:comment` | Add comment |
| GET | `/projects/{project_id}/comments` | `project:read` | Project thread |
| POST | `/projects/{project_id}/comments` | `project:comment` | Add comment |

---

## Attachments

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| POST | `/attachments/upload-url` | `task:update` or `project:update` | Presigned upload URL |
| POST | `/attachments` | same | Register metadata after upload |
| GET | `/attachments/{id}` | `task:read` | Metadata + download URL |
| DELETE | `/attachments/{id}` | `task:update` | Delete |

**Upload flow:** request presigned URL → PUT to S3 → register attachment with `storage_key`, checksum.

---

## Notifications

| Method | Path | Tenant | Description |
| --- | --- | --- | --- |
| GET | `/notifications` | Optional | Cursor list for user |
| POST | `/notifications/{id}/read` | Optional | Mark read |
| POST | `/notifications/read-all` | Optional | Mark all read |
| GET | `/notifications/preferences` | Yes | Get preferences |
| PATCH | `/notifications/preferences` | Yes | Update |

---

## Billing

| Method | Path | Tenant | Description |
| --- | --- | --- | --- |
| GET | `/billing/plans` | No | Public plan catalog |
| GET | `/billing/subscription` | Yes | Current subscription |
| POST | `/billing/checkout` | Yes | Stripe Checkout session |
| POST | `/billing/portal` | Yes | Stripe Customer Portal session |
| POST | `/billing/webhooks/stripe` | No (signed) | Stripe webhooks |

---

## Audit

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| GET | `/audit/events` | `audit:read` | Filterable audit log (offset) |

---

## Analytics

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| GET | `/analytics/overview` | `project:read` | Dashboard KPIs |
| GET | `/analytics/tasks/throughput` | `project:read` | Time series |

---

## Admin (super admin)

| Method | Path | Description |
| --- | --- | --- |
| GET | `/admin/organizations` | Search orgs |
| GET | `/admin/organizations/{id}` | Org detail |
| GET | `/admin/users` | Search users |
| POST | `/admin/users/{id}/suspend` | Suspend user |
| GET | `/admin/audit` | Platform audit |

All admin routes require system permission `admin:*` and emit audit events.

---

## Permission catalog (seed)

| Key | Description |
| --- | --- |
| `organization:read` | View org |
| `organization:update` | Edit org settings |
| `organization:manage_members` | Invites, roles, remove |
| `team:*` | Team CRUD and membership |
| `project:*` | Project CRUD |
| `task:*` | Task CRUD, assign, transition, comment |
| `workflow:*` | Workflow template management |
| `billing:manage` | Checkout, portal |
| `audit:read` | View audit log |
| `admin:*` | Platform super admin |

Builtin roles map to subsets (see [DATABASE_DESIGN.md](DATABASE_DESIGN.md)).

---

## Changelog

API changes recorded in [CHANGELOG.md](CHANGELOG.md) under `API` section.