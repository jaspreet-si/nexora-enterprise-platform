# Deployment

Production deployment reference for Nexora on AWS. **Phase 1 does not deploy any infrastructure.**

## Environments

| Environment | Purpose | Data |
| --- | --- | --- |
| local | Developer machines | Docker Compose, synthetic data |
| staging | Pre-production validation | Anonymized fixtures |
| production | Customer traffic | Live data |

## Reference architecture (AWS)

```mermaid
flowchart TB
  subgraph public [Public]
    Users[Clients]
    Stripe[Stripe]
  end
  subgraph vpc [VPC]
    ALB[Application_Load_Balancer]
    subgraph ecs [ECS_Fargate]
      API[Nexora_API_tasks]
      Worker[Celery_worker_tasks]
      Beat[Celery_beat_task]
    end
    RDS[(RDS_PostgreSQL)]
    Cache[(ElastiCache_Redis)]
  end
  S3[(S3_attachments)]
  SM[Secrets_Manager]
  CW[CloudWatch]
  Users --> ALB --> API
  Stripe --> ALB
  API --> RDS
  API --> Cache
  API --> S3
  Worker --> RDS
  Worker --> Cache
  Beat --> Cache
  API --> SM
  Worker --> SM
  API --> CW
```

## Components

### API service

- **Image:** Multi-stage Dockerfile, non-root user (Phase 2).
- **Entry:** Uvicorn with multiple workers (`WEB_CONCURRENCY`).
- **Health:** ALB target group → `/health/live`, `/health/ready`.
- **Scaling:** Target tracking on CPU or request count per task.

### Celery workers

- Same image, different command: `celery -A app.infrastructure.celery worker`.
- Concurrency tuned separately from API workers.
- Beat as single-instance service (leader).

### PostgreSQL (RDS)

- PostgreSQL 16+, Multi-AZ in production.
- Automated backups, encryption at rest.
- Dedicated application user with least privilege (no `SUPERUSER`).
- Connection limits sized per [database-lifecycle.md](docs/architecture/database-lifecycle.md).

### Redis (ElastiCache)

- Broker + result backend + cache + rate limits.
- AUTH token in Secrets Manager.
- Separate logical DB indexes or key prefixes per concern.

### S3

- Bucket per environment; SSE-S3 or KMS.
- CORS for presigned uploads from browser clients.
- Lifecycle rules for orphaned uploads.

### Secrets

Store in **Secrets Manager:**

- `DATABASE_URL`
- `REDIS_URL`
- JWT signing keys
- `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`
- OAuth client secrets
- MFA encryption key

Inject as environment variables in ECS task definition.

## Networking

- API in private subnets; ALB public.
- RDS and Redis in private subnets; security groups allow only ECS tasks.
- No public Redis or Postgres ports.

## Migrations

Run Alembic before or during deploy:

1. ECS run-task with `alembic upgrade head` (one-off), or
2. Init container in task definition before API container starts.

Failed migration blocks rollout.

## Docker Compose (local)

Described for Phase 2:

| Service | Image / build |
| --- | --- |
| api | Build `Dockerfile` |
| postgres | `postgres:16` |
| redis | `redis:7` |
| worker | Same as api |
| beat | Same as api |
| mailpit | Email capture |
| minio | S3-compatible storage |
| prometheus, grafana, otel-collector | Observability stack |

See [infrastructure/docker/README.md](infrastructure/docker/README.md).

## CI/CD (Phase 4)

GitHub Actions:

1. Lint (Ruff) + typecheck (Mypy)
2. Tests with testcontainers
3. Security scan (pip-audit, bandit)
4. Build and push image to ECR
5. Deploy to staging on `main`; production on tagged release (manual approval)

Workflow files under `.github/workflows/` (not yet created).

## Configuration per environment

Use environment variables (see `.env.example`). Production differences:

- `DEBUG=false`
- `CORS_ORIGINS` explicit list
- RS256 JWT keys
- Stricter rate limits
- Sentry DSN enabled

## Rollback

- ECS: deploy previous task definition revision.
- Database: backward-compatible migrations only; destructive changes use expand/contract pattern.
- Stripe: webhook replay from dashboard if processing lagged.

## Monitoring and alerts

- CloudWatch logs from ECS tasks (JSON).
- Prometheus metrics scraped from `/metrics` (Phase 4) or OTEL collector.
- Alerts: 5xx rate, readiness failures, RDS connections, Redis memory, Celery queue depth.

Details: [PERFORMANCE.md](PERFORMANCE.md), [infrastructure/monitoring/README.md](infrastructure/monitoring/README.md).

## Disaster recovery

- RDS automated backups + optional cross-region read replica (future).
- S3 versioning for attachments bucket.
- Document RTO/RPO targets per environment in runbooks (Phase 5).

## Related

- [infrastructure/deployment/README.md](infrastructure/deployment/README.md)
- [DEVELOPMENT_GUIDE.md](DEVELOPMENT_GUIDE.md)