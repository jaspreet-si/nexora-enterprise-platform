# Database design

PostgreSQL is the system of record for Nexora. Schema is managed with Alembic (Phase 2+). Entity-relationship overview: [docs/diagrams/er-diagram.mmd](docs/diagrams/er-diagram.mmd).

## Design principles

- **Third normal form** for core entities; JSONB only for settings, limits, and flexible metadata.
- **Foreign keys** with explicit `ON DELETE` behavior documented per table.
- **Tenant column** `organization_id` on all organization-owned rows; composite indexes lead with `organization_id`.
- **UUID primary keys** (`gen_random_uuid()`) for public identifiers; no sequential ID leakage.
- **Timestamps** `created_at`, `updated_at` (UTC, `timestamptz`); soft delete via `deleted_at` where needed.
- **Check constraints** for enums and status fields where not using PostgreSQL ENUM types (prefer CHECK + text for simpler migrations).

## Identity and authentication

### `users`

Global user identity (not tenant-scoped).

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| email | citext UNIQUE | Case-insensitive email |
| password_hash | text NULL | NULL if OAuth-only |
| display_name | varchar(255) | |
| avatar_url | text NULL | |
| email_verified_at | timestamptz NULL | |
| mfa_secret_encrypted | bytea NULL | Encrypted TOTP secret |
| mfa_enabled | boolean | Default false |
| failed_login_count | int | Reset on success |
| locked_until | timestamptz NULL | |
| is_active | boolean | Soft deactivation |
| created_at, updated_at | timestamptz | |

Indexes: `UNIQUE(email)`, partial index on `is_active = true`.

### `user_credentials_oauth`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| user_id | uuid FK → users | ON DELETE CASCADE |
| provider | varchar(32) | `google`, `microsoft` |
| provider_subject | varchar(255) | |
| linked_at | timestamptz | |

UNIQUE `(provider, provider_subject)`.

### `email_verification_tokens`, `password_reset_tokens`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| user_id | uuid FK | |
| token_hash | char(64) | SHA-256 of token |
| expires_at | timestamptz | |
| used_at | timestamptz NULL | |

Index: `(token_hash)` where `used_at IS NULL`.

### `user_sessions`

Server-side session metadata ([ADR 0004](docs/adr/0004-session-and-refresh-token-storage.md)).

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | Session id (`sid` in JWT) |
| user_id | uuid FK | |
| created_at | timestamptz | |
| last_activity_at | timestamptz | |
| expires_at | timestamptz | |
| revoked_at | timestamptz NULL | |
| ip_hash | char(64) NULL | SHA-256 of IP + salt |
| user_agent | text NULL | Truncated |
| device_label | varchar(255) NULL | Client hint |

Partial index: `(user_id)` WHERE `revoked_at IS NULL AND expires_at > now()`.

### `refresh_tokens`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| session_id | uuid FK → user_sessions | |
| token_hash | char(64) UNIQUE | SHA-256 of opaque token |
| family_id | uuid | Rotation family |
| issued_at | timestamptz | |
| expires_at | timestamptz | |
| revoked | boolean | |
| replaced_by_id | uuid NULL FK → refresh_tokens | |

Reuse detection: presenting a revoked token that has `replaced_by_id` set triggers family revocation.

## Organizations and membership

### `organizations`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| name | varchar(255) | |
| slug | citext UNIQUE | URL-safe |
| settings | jsonb | Default `{}` |
| stripe_customer_id | varchar(255) NULL | |
| created_at, updated_at | timestamptz | |

GIN index on `settings` only if query patterns require (optional).

### `organization_memberships`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK | |
| user_id | uuid FK | |
| status | varchar(32) | `active`, `suspended`, `left` |
| joined_at | timestamptz | |

UNIQUE `(organization_id, user_id)`. Index `(user_id, status)`.

### `organization_invitations`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK | |
| email | citext | Invitee email |
| role_id | uuid FK → roles | |
| token_hash | char(64) | |
| invited_by_user_id | uuid FK | |
| expires_at | timestamptz | |
| accepted_at | timestamptz NULL | |

## RBAC

### `permissions`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| key | varchar(128) UNIQUE | e.g. `task:assign` |
| description | text | |

### `roles`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid NULL FK | NULL = system role |
| name | varchar(64) | |
| scope | varchar(32) | `system`, `organization` |
| is_builtin | boolean | Seed roles |

UNIQUE `(organization_id, name)` for org roles.

### `role_permissions`

M2M `(role_id, permission_id)` PK composite.

### `membership_roles`

| Column | Type | Notes |
| --- | --- | --- |
| membership_id | uuid FK | |
| role_id | uuid FK | |

### `resource_role_bindings` (optional grants)

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK | |
| role_id | uuid FK | |
| resource_type | varchar(32) | `project`, `team` |
| resource_id | uuid | |

UNIQUE `(role_id, resource_type, resource_id)`.

## Teams and projects

### `teams`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK | |
| name | varchar(255) | |
| description | text NULL | |

Index `(organization_id, name)`.

### `team_memberships`

UNIQUE `(team_id, user_id)`; FK to `users`.

### `projects`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK | |
| name | varchar(255) | |
| key | varchar(16) | Short key unique per org |
| visibility | varchar(32) | `private`, `team`, `organization` |
| workflow_id | uuid FK | |
| archived_at | timestamptz NULL | |

UNIQUE `(organization_id, key)`.

### `project_team_links`

M2M `project_id`, `team_id`.

## Workflows

### `workflows`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK | |
| name | varchar(255) | |
| is_default | boolean | |

### `workflow_states`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| workflow_id | uuid FK | |
| key | varchar(64) | e.g. `todo`, `done` |
| position | int | Order |

UNIQUE `(workflow_id, key)`.

### `workflow_transitions`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| workflow_id | uuid FK | |
| from_state_id | uuid FK | |
| to_state_id | uuid FK | |
| name | varchar(64) | |

UNIQUE `(workflow_id, from_state_id, to_state_id)`.

## Tasks

### `tasks`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| project_id | uuid FK | Denormalized `organization_id` for indexing |
| organization_id | uuid FK | Must match project's org |
| title | varchar(500) | |
| description | text NULL | |
| state_id | uuid FK → workflow_states | |
| assignee_id | uuid NULL FK → users | |
| priority | smallint | CHECK 0–4 |
| due_at | timestamptz NULL | |
| created_by_id | uuid FK | |

Indexes: `(organization_id, project_id, updated_at DESC)`, `(assignee_id)` partial open tasks.

### `task_labels`, `task_label_assignments`

Labels scoped to `organization_id`; assignments M2M.

## Collaboration

### `comment_threads`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK | |
| target_type | varchar(32) | `task`, `project` |
| target_id | uuid | |

### `comments`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| thread_id | uuid FK | |
| author_id | uuid FK | |
| body | text | |
| created_at | timestamptz | |

### `attachments`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK | |
| target_type, target_id | | Polymorphic |
| storage_key | text | S3 key |
| content_type | varchar(128) | |
| size_bytes | bigint | CHECK > 0 |
| checksum_sha256 | char(64) | |
| uploaded_by_id | uuid FK | |
| scan_status | varchar(32) | `pending`, `clean`, `rejected` |

## Notifications

### `notifications`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| user_id | uuid FK | |
| organization_id | uuid NULL FK | |
| kind | varchar(64) | |
| payload | jsonb | |
| read_at | timestamptz NULL | |
| created_at | timestamptz | |

Cursor pagination index: `(user_id, created_at DESC, id DESC)`.

### `notification_deliveries`

Tracks email/push attempts (channel, status, error).

## Billing (Stripe)

### `subscription_plans`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| code | varchar(64) UNIQUE | `starter`, `pro` |
| stripe_price_id | varchar(255) | |
| limits | jsonb | seats, projects, storage |

### `organization_subscriptions`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK UNIQUE | |
| plan_id | uuid FK | |
| stripe_subscription_id | varchar(255) UNIQUE | |
| status | varchar(32) | Mirrors Stripe |
| current_period_end | timestamptz | |

### `billing_events`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| stripe_event_id | varchar(255) UNIQUE | Idempotency |
| event_type | varchar(128) | |
| payload | jsonb | Redacted |
| processed_at | timestamptz | |

## Platform tables

### `audit_logs` (append-only)

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid NULL FK | |
| actor_user_id | uuid NULL FK | |
| action | varchar(128) | |
| resource_type | varchar(64) | |
| resource_id | uuid NULL | |
| metadata | jsonb | |
| ip_hash | char(64) NULL | |
| created_at | timestamptz | |

Index `(organization_id, created_at DESC)`. Application code does not UPDATE/DELETE.

### `outbox_messages`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid NULL FK | |
| aggregate_type | varchar(64) | |
| aggregate_id | uuid NULL | |
| event_type | varchar(128) | |
| payload | jsonb | |
| created_at | timestamptz | |
| published_at | timestamptz NULL | |
| retry_count | int | |

Partial index WHERE `published_at IS NULL` for poller.

### `idempotency_keys`

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid PK | |
| organization_id | uuid FK | |
| user_id | uuid FK | |
| key | varchar(128) | Client idempotency key |
| request_hash | char(64) | |
| response_body | jsonb | Cached response |
| created_at | timestamptz | |

UNIQUE `(organization_id, user_id, key)`. TTL cleanup job.

## Row-Level Security (optional)

Application enforces `organization_id` filters first. Optional RLS policies (Phase 4):

```sql
-- Example policy pattern (not applied in Phase 2)
ALTER TABLE tasks ENABLE ROW LEVEL SECURITY;
CREATE POLICY tasks_tenant ON tasks
  USING (organization_id = current_setting('app.current_organization_id')::uuid);
```

Session variable set in Unit of Work when RLS is enabled: `SET LOCAL app.current_organization_id = :org_id`.

See [ADR 0007](docs/adr/0007-optional-postgres-rls.md).

## Migration and seed data

Phase 3 migrations will seed:

- Global `permissions` catalog
- System role `super_admin`
- Per-org builtin roles on organization creation (use case + transaction)

## Query patterns and N+1 avoidance

- List endpoints use `selectinload` / joinedload for bounded relationships (task assignee, project workflow).
- Cursor pagination uses keyset on `(created_at, id)`.
- Analytics rollups use separate read queries or materialized views refreshed by Celery.

## Connection pooling

Not a schema concern, but pool sizing must account for API workers + Celery concurrency. See [database-lifecycle.md](docs/architecture/database-lifecycle.md).