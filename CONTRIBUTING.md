# Contributing

Thank you for contributing to Nexora. This project targets production-grade quality; please read the architecture docs before large changes.

## Getting started

1. Read [README.md](README.md) and [ARCHITECTURE.md](ARCHITECTURE.md).
2. Follow [DEVELOPMENT_GUIDE.md](DEVELOPMENT_GUIDE.md) for local setup (Phase 2+).
3. Review [docs/ROADMAP.md](docs/ROADMAP.md) for current phase scope.

## Branch and commit conventions

- Feature branches: `feature/<short-description>`
- Fixes: `fix/<issue-id>-<description>`
- Commits: imperative mood, concise subject (`Add task transition use case`)

## Pull request checklist

- [ ] Tests added or updated for behavior change
- [ ] Security impact considered (tenant isolation, authz)
- [ ] Alembic migration if schema changed
- [ ] API changes reflected in [API_DOCUMENTATION.md](API_DOCUMENTATION.md) and [CHANGELOG.md](CHANGELOG.md)
- [ ] Ruff and Mypy pass
- [ ] No secrets or `.env` files committed

## Architecture rules

- Business logic in domain/application layers only.
- New modules follow [module boundaries](docs/architecture/module-boundaries.md).
- Significant decisions: add an ADR under `docs/adr/`.

## Code review focus

- Correctness and tenant isolation
- Transaction boundaries and outbox usage for side effects
- Permission checks on new endpoints
- N+1 queries and index usage

## Security disclosure

**Do not** open public issues for security vulnerabilities.

Report to the maintainers privately with:

- Description and impact
- Steps to reproduce
- Suggested fix if known

We will acknowledge within 72 hours and coordinate disclosure timeline.

## License

Contribution terms will be defined when the repository license is published.