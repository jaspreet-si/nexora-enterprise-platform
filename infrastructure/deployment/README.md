# Deployment reference (design)

Nexora targets AWS-ready deployment without claiming live infrastructure in Phase 1.

## Reference topology

See [DEPLOYMENT.md](../../DEPLOYMENT.md) for the full production architecture.

| Component | AWS service (reference) | Notes |
| --- | --- | --- |
| API | ECS Fargate or EC2 + ALB | Horizontal scaling; health `/health/ready` |
| Workers | ECS Fargate (Celery) | Separate task definition from API |
| PostgreSQL | RDS PostgreSQL 16+ | Multi-AZ in production |
| Redis | ElastiCache Redis | Broker, cache, rate limits |
| Object storage | S3 | Attachments; presigned uploads |
| Secrets | Secrets Manager | DB URLs, JWT keys, Stripe, OAuth |
| Logs/metrics | CloudWatch + OTEL | Traces to collector; Prometheus remote write optional |

## Deployment flow (Phase 4 CI)

1. Build and scan Docker image
2. Run Alembic migrations (one-off ECS task or init container)
3. Rolling deploy API tasks
4. Deploy worker/beat tasks with same image tag
5. Smoke test health endpoints

Infrastructure-as-code (Terraform/CDK) is out of scope for Phase 1; this folder will accumulate environment-specific artifacts as they are implemented.