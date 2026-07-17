# Multi-Tenant SaaS Backend

A production-style multi-tenant SaaS backend: multiple organizations (tenants) sharing
one deployment, with hard data isolation, JWT auth, and role-based access control.

**Stack:** Python, FastAPI, PostgreSQL (async SQLAlchemy 2.0), JWT, Alembic, Docker, AWS (ECS Fargate / RDS).

## Elevator pitch (30 seconds)

> "I built a multi-tenant SaaS backend in FastAPI where multiple organizations share the same
> database tables, but every query is scoped by `organization_id` pulled straight from a signed
> JWT — so it's not a filter I remember to add per-endpoint, it's baked into the auth dependency
> every route uses. I've got 3 roles — owner, admin, member — enforced with a reusable RBAC
> dependency, async SQLAlchemy with Alembic migrations, and I wrote tests that actually try to
> break the isolation: create data in org A, log in as org B, confirm you get a 404 not a 403,
> because I don't want to even confirm the record exists to someone outside the tenant.
> It's Dockerized with a docker-compose for local dev against real Postgres, and there's a full
> AWS ECS Fargate + RDS deployment doc with the task definition included."

## Tenant isolation strategy — and why this one

There are 3 common approaches to multi-tenancy:
1. **Database-per-tenant** — strongest isolation, most ops overhead (migrations x N tenants).
2. **Schema-per-tenant** — good isolation, moderate complexity.
3. **Shared tables + `organization_id` column** — what this project uses. Cheapest to run,
   easiest to migrate, and the industry-default for small/mid SaaS (Slack-style workspaces,
   most B2B startups) before they hit real scale.

The risk with option 3 is a developer forgetting the `WHERE organization_id = ...` filter on
one query and leaking data cross-tenant. This project closes that gap two ways:
- `get_current_org_id()` pulls `org_id` directly out of the verified JWT (see `app/core/deps.py`) —
  it's not something a client can supply or a route can forget to check.
- Every CRUD function in `app/crud/*.py` takes `organization_id` as a **required** parameter,
  and `tests/test_tenant_isolation.py` proves cross-tenant reads/writes fail (org B gets a 404 for
  org A's resources, not a 403 — we don't even reveal the ID exists).

## RBAC model

| Role   | Can do |
|--------|--------|
| owner  | Everything, including changing other users' roles (only owner can do this) |
| admin  | Invite/manage users, delete projects |
| member | Create/read projects, read team roster, cannot invite users or delete projects |

Enforced via a dependency factory: `Depends(require_role(UserRole.OWNER, UserRole.ADMIN))`.

## Project structure

```
app/
  main.py              FastAPI app + router registration
  config.py            Pydantic settings from env vars
  database.py           Async SQLAlchemy engine/session
  models/               Organization, User, Project (SQLAlchemy models)
  schemas/               Pydantic request/response models
  core/
    security.py          password hashing + JWT create/decode
    deps.py               get_current_user, get_current_org_id, require_role
  crud/                  DB access layer — every query filtered by organization_id
  api/                   auth, users, organizations, projects routers
alembic/                 migrations (initial schema in versions/0001_initial_schema.py)
tests/                   pytest + httpx async tests, SQLite in-memory for speed
deploy/aws/              ECS task definition + step-by-step AWS deployment guide
Dockerfile, docker-compose.yml
```

## Running locally

```bash
cp .env.example .env          # edit JWT_SECRET_KEY at minimum
docker compose up --build     # starts Postgres + API, runs migrations automatically
```
API docs: http://localhost:8000/docs

## Running tests

```bash
pip install -r requirements.txt
pytest -v
```
14 tests covering: signup/login/refresh, RBAC enforcement (owner/admin/member boundaries),
and tenant isolation (the core "multi-tenant" claim — proven, not assumed).

## API quick tour

```bash
# 1. Sign up -> creates a new organization + you as its owner
curl -X POST localhost:8000/api/auth/signup -H "Content-Type: application/json" -d '{
  "organization_name": "Acme Corp", "email": "you@acme.com", "password": "supersecret123"
}'
# -> {"access_token": "...", "refresh_token": "..."}

# 2. Use the access token for everything else
curl localhost:8000/api/users/me -H "Authorization: Bearer <access_token>"

# 3. Create a tenant-scoped resource
curl -X POST localhost:8000/api/projects -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" -d '{"name": "First Project"}'
```

## Deploying to AWS

Full step-by-step in [`deploy/aws/DEPLOY.md`](deploy/aws/DEPLOY.md): ECR -> RDS (Multi-AZ) ->
ECS Fargate (3 replicas behind an ALB) -> Secrets Manager for `DATABASE_URL`/`JWT_SECRET_KEY` ->
optional auto-scaling policy. Task definition is at `deploy/aws/ecs-task-definition.json`.

## Anticipated interview questions

**"How do you stop org A from seeing org B's data?"**
Every authenticated request carries a JWT with `org_id` baked in at login time. The
`get_current_org_id` dependency reads it from the verified token — never from a URL param or
request body — and every CRUD function requires `organization_id` as an argument, so there's no
code path that queries without it. I also test this directly, not just by inspection.

**"Why 404 instead of 403 when org B requests org A's project by ID?"**
403 confirms the resource exists but you're not allowed — that's a (small) information leak
across tenants. 404 tells an attacker nothing about what other tenants have.

**"Why JWT and not sessions?"**
Stateless — no server-side session store needed, which matters once you're running multiple
API replicas behind a load balancer (exactly the ECS Fargate setup here). Trade-off: revoking a
single token before expiry needs an extra mechanism (denylist/short expiry + refresh rotation),
which is why access tokens are short-lived (30 min) and refresh tokens are separate.

**"How would this scale?"**
The app is stateless (no in-memory session state), so horizontal scaling is just adding more
Fargate tasks behind the ALB — included in the deploy doc with a CPU-based auto-scaling policy.
The database is the eventual bottleneck; next steps would be read replicas and, if one tenant
gets huge, migrating just that tenant to its own schema/database.

## Honest limitations (worth naming in an interview)

- No password reset flow yet (would need email service integration).
- No rate limiting on `/api/auth/login` (would add for real production use — brute force protection).
- JWTs aren't revocable before expiry (mitigated by short 30-min access token life).
- Single Postgres instance in the local docker-compose; production uses RDS Multi-AZ (see deploy doc).
