# Zipline Delivery API

A small Python CRUD service for managing drone delivery requests. This project is designed as **interview practice** for Zipline's collaborative code review session — focused on backend architecture, reliability, scalability, and production trade-offs rather than live coding.

**Role context:** [Senior Software Engineer, Enterprise Systems](https://www.zipline.com/careers/open-roles/7674944003)

## What this service does

The API manages delivery lifecycle operations for an enterprise logistics platform:

- Create and list delivery requests
- Fetch, update, and delete deliveries
- Assign operators to deliveries
- Cancel in-flight requests
- Health and readiness probes for orchestration

Domain model:

```
pending → assigned → in_transit → delivered
   ↓         ↓           ↓
cancelled  cancelled   cancelled
```

## Quick start

### Option A: Docker (recommended)

```bash
cp .env.example .env
make docker-up
```

API available at `http://localhost:8080`

### Option B: Local development

```bash
# Start Postgres only
docker compose up db -d

# Apply migrations (install goose: go install github.com/pressly/goose/v3/cmd/goose@latest)
cp .env.example .env
make migrate-up

# Run API
make run
```

### Verify

```bash
curl http://localhost:8080/healthz
curl http://localhost:8080/readyz
curl http://localhost:8080/api/v1/deliveries
```

## API overview

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/deliveries` | Create delivery |
| `GET` | `/api/v1/deliveries` | List deliveries (`status`, `customer_id`, `priority`, `limit`, `offset`) |
| `GET` | `/api/v1/deliveries/{id}` | Get delivery |
| `PATCH` | `/api/v1/deliveries/{id}` | Update delivery fields / status |
| `DELETE` | `/api/v1/deliveries/{id}` | Delete pending delivery |
| `POST` | `/api/v1/deliveries/{id}/assign` | Assign operator |
| `POST` | `/api/v1/deliveries/{id}/cancel` | Cancel delivery |
| `GET` | `/healthz` | Liveness probe |
| `GET` | `/readyz` | Readiness probe (checks DB) |

### Example requests

```bash
# Create
curl -X POST http://localhost:8080/api/v1/deliveries \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "cust-200",
    "pickup_address": "Zipline Hub C",
    "dropoff_address": "100 Market St",
    "priority": "express",
    "notes": "Lab samples"
  }'

# Assign operator (op-001 and op-002 are available; op-003 is not)
curl -X POST http://localhost:8080/api/v1/deliveries/{id}/assign \
  -H "Content-Type: application/json" \
  -d '{"operator_id": "op-001"}'

# Update status
curl -X PATCH http://localhost:8080/api/v1/deliveries/{id} \
  -H "Content-Type: application/json" \
  -d '{"status": "in_transit"}'
```

## Project structure

```
app/
  main.py                 # Application entrypoint, wiring, graceful shutdown
  config/                 # Environment-based configuration
  domain/                 # Core types, status transitions, validation rules
  repository/             # Postgres persistence layer
  service/                # Business logic and orchestration
  handler/                # HTTP routes and response mapping (FastAPI)
  middleware/             # Logging, request IDs
  database/               # Connection pool setup (psycopg)
  apperrors/              # Typed application errors
tests/                    # Unit tests (pytest)
migrations/               # SQL migrations (goose)
```

**Stack:** FastAPI, uvicorn, psycopg3, Pydantic

## Architecture

```mermaid
flowchart LR
  Client --> Router
  Router --> Handler
  Handler --> Service
  Service --> Repository
  Repository --> Postgres[(Postgres)]
  Service --> OperatorChecker[Operator Checker]
```

**Layer responsibilities:**

- **Handler** — HTTP concerns: parsing, status codes, JSON envelopes
- **Service** — Business rules: validation, state transitions, operator checks
- **Repository** — Data access only; no business logic
- **Domain** — Shared types and core invariants

## Interview walkthrough

Use this repo to practice articulating trade-offs. The code is intentionally realistic — not broken, but not production-perfect. **Try to find issues yourself before reading [Solutions](#solutions) at the bottom.**

Strong interview answers explain *why* you'd change something and what you'd prioritize — not just what's wrong.

### How to use this guide

1. Run the app and trace one request through all layers (see [Architecture](#architecture))
2. Work through each stop below — note the **files to open** and **questions to ask**
3. Fill in the worksheet as you go
4. Only open **Solutions** when you're done (or stuck)

### Phase 0: Get your bearings

**Open:** `README.md` (API table), then trace a single `POST /api/v1/deliveries` through:

- `app/handler/delivery.py` → `Create`
- `app/service/delivery.py` → `Create`
- `app/repository/delivery.py` → `Create`

**Ask yourself:**
- What does each layer own? What does it *not* do?
- Where does validation happen? Where does SQL live?

---

### Phase 1: Domain model

**Open:** `app/domain/delivery.py`

**Focus on:** `Delivery` dataclass, `DeliveryStatus` constants, `can_transition_to()`, `UpdateDeliveryInput`

**Ask yourself:**
- What states exist? Draw the lifecycle on paper.
- Which transitions are allowed? Which are forbidden?
- Why are some update fields optional (`Optional[str]`) and others aren't?
- Where *should* business rules live — domain, service, or repository?

---

### Phase 2: Trace operations end-to-end

Pick each operation and follow it through handler → service → repository:

| Operation | Start here |
|-----------|------------|
| Update status | `handler/delivery.py` → `service.Update` → `repository.Update` |
| Assign operator | `handler/delivery.py` → `service.AssignOperator` → `repository.AssignOperator` |
| Delete | `handler/delivery.py` → `service.Delete` → `repository.Delete` |
| Cancel | `handler/delivery.py` → `service.Cancel` |

**Ask yourself (for every operation):**
- What checks happen *before* the DB write?
- How many DB round trips are there?
- Could anything change between a check and a write?
- What happens if two requests hit this at the same time?

---

### Phase 3: Compare similar paths

Don't read these in isolation — compare the pairs:

**Pair A — two ways to change status**
- `app/service/delivery.py` → `Update()` when `input.Status` is set
- `app/service/delivery.py` → `AssignOperator()` → `app/repository/delivery.py` → `AssignOperator()`

**Pair B — two ways to cancel**
- `POST /api/v1/deliveries/{id}/cancel` in `app/handler/delivery.py`
- `PATCH /api/v1/deliveries/{id}` with a status change in `app/handler/delivery.py`

**Pair C — list and pagination**
- `app/handler/delivery.py` → `List()`
- `app/service/delivery.py` → `List()`
- `app/repository/delivery.py` → `List()`

**Ask yourself:**
- Do both paths in each pair follow the same rules?
- Does the list response give clients everything they need to paginate at scale?

---

### Phase 4: Database layer

**Open:**
- `migrations/001_create_deliveries.sql`
- `app/repository/delivery.py` (especially `List`, `Update`, `AssignOperator`, `Delete`)

**Ask yourself:**
- What indexes exist? What queries do they support?
- What happens with `GET /deliveries?status=pending&customer_id=cust-100`?
- How is `Update` SQL built? Anything to watch for?
- Is `Delete` a hard delete? Who decided that, and where?

---

### Phase 5: Production wiring

**Open:**
- `cmd/api/main.py`
- `app/config/config.py`
- `app/database/postgres.py`
- `app/handler/health.py`
- `app/middleware/logging.py`

**Ask yourself:**
- What happens on `SIGTERM`? What's missing for Kubernetes?
- What's the difference between `/healthz` and `/readyz`?
- What gets logged on every request? What's *not* logged?
- Where is auth? Where would you add it?
- Are timeouts consistent across the stack?

---

### Phase 6: Errors and API contract

**Open:**
- `app/apperrors/errors.py`
- `app/handler/delivery.py` → `writeError`, `statusFromCode`

**Ask yourself:**
- What does a client receive on failure?
- Are HTTP status codes always the right choice for the error type?
- Could a client build good retry logic from these errors?

---

### Phase 7: Tests

**Open:**
- `app/domain/delivery_test.py`
- `app/service/delivery_test.py`
- `app/handler/delivery_test.py`

**Ask yourself:**
- What behaviors are tested?
- What risks have *no* test coverage?
- Do the mocks reflect real production behavior?

---

### Phase 8: Enterprise systems (Zipline-specific)

**Open:** the full codebase with these integration questions in mind:

**Ask yourself:**
- How would this connect to fleet management, inventory, or customer notifications?
- What happens when a drone is rerouted mid-flight? Does the API model that?
- What if the DB write succeeds but a downstream notification fails?
- What SLAs matter for `critical` priority deliveries?
- How would multi-region deployment affect status consistency?

---

### Your worksheet

| File / area | What I noticed | Risk (low/med/high) | What I'd change first |
|-------------|----------------|---------------------|------------------------|
| | | | |
| | | | |
| | | | |

Aim for **8–12 rows** before opening Solutions.

### When you find something

Practice this structure out loud:

1. **Observe** — "In X, we do A then B..."
2. **Risk** — "Under concurrency / at scale / in prod, that means..."
3. **Fix** — "I'd address it by..."
4. **Priority** — "I'd do this now vs later because..."

### Short on time? Prioritize these files

1. `app/domain/delivery.py`
2. `app/service/delivery.py` (read the whole file)
3. `app/repository/delivery.py` — `AssignOperator`, `Update`, `List`, `Delete`
4. `app/handler/delivery.py` — `List` and error mapping
5. `cmd/api/main.py`

## Commands

```bash
make install       # Create venv and install dependencies
make test          # Run tests
make lint          # ruff check (optional)
make docker-up     # Full stack
make docker-down   # Tear down
```

## Push to GitHub for the interview

```bash
git init
git add .
git commit -m "Initial delivery API scaffold for interview practice"
gh repo create zipline-delivery-api --public --source=. --push
```

Share the repo URL during the session so you can walk through it together in the browser.

---

## Solutions

<details>
<summary><strong>Spoilers — open only after you've worked through the walkthrough</strong></summary>

### 1. Reliability & correctness

#### Race condition in operator assignment
**Where:** `app/service/delivery.py` → `AssignOperator` (lines ~149–178)

**The problem:** The service does three separate steps: read delivery → check operator availability → write assignment. Two concurrent requests can both pass the availability check and both write — last write wins, or the same operator gets double-booked.

**The answer:** Wrap the check and update in a single database transaction with row-level locking:

```sql
BEGIN;
SELECT * FROM deliveries WHERE id = $1 FOR UPDATE;
-- verify status, check operator availability
UPDATE deliveries SET operator_id = $2, status = 'assigned' WHERE id = $1;
COMMIT;
```

Best fix for this codebase: add a `version` column (optimistic locking) or use `FOR UPDATE` (pessimistic locking). Also add an idempotency key header on the assign endpoint so retries don't double-assign. Longer term, a queue-based assignment worker removes the race entirely.

**Priority:** High — this is a real correctness bug under concurrent load.

---

#### Status transitions bypassed by AssignOperator
**Where:** `app/domain/delivery.py` → `CanTransitionTo`, `app/repository/delivery.py` → `AssignOperator` (lines ~180–197)

**The problem:** `Update()` validates transitions via `CanTransitionTo()`, but `AssignOperator()` sets `status = 'assigned'` directly in SQL without calling that logic. A delivery in `in_transit` could theoretically be re-assigned because the service only blocks `cancelled` and `delivered`, not `in_transit`.

**The answer:** This is a bug / inconsistency. All status changes should go through one path. Options:
1. Call `CanTransitionTo(StatusAssigned)` in the service before assigning
2. Have `AssignOperator` in the repository only set `operator_id`, and let the service call `Update` for the status change
3. Centralize all transitions in a dedicated state machine module

Rule of thumb: **business rules belong in the service layer**; the repository should not silently change status.

**Priority:** Medium — works for happy path, breaks down on edge cases.

---

#### Read-then-write race in Update
**Where:** `app/service/delivery.py` → `Update` (lines ~107–146)

**The problem:** Service reads the delivery, validates the transition, then writes in a separate call. Another request can change the status between the read and the write (TOCTOU — time-of-check-time-of-use).

**The answer:** Same fix as assignment — use a transaction with `SELECT ... FOR UPDATE`, or optimistic locking with a `version` column:

```sql
UPDATE deliveries SET status = $1, version = version + 1
WHERE id = $2 AND version = $3;
-- if 0 rows affected, someone else changed it first → return 409
```

**Priority:** High — same class of bug as assignment.

---

#### Hard delete vs soft delete
**Where:** `app/service/delivery.py` → `Delete`, `app/repository/delivery.py` → `Delete`

**The problem:** `DELETE FROM deliveries` permanently removes the row. Only `pending` deliveries can be deleted, but once deleted there's no audit trail, no recovery, and no way to notify downstream systems.

**The answer:** For enterprise systems, use soft deletes:
- Add `deleted_at TIMESTAMPTZ` column
- `DELETE` endpoint sets `deleted_at = NOW()` instead of removing the row
- All queries add `WHERE deleted_at IS NULL`
- Keep hard delete only for GDPR "right to be forgotten" with a separate admin process

Benefits: audit compliance, operational recovery ("oops" undo), downstream event replay.

**Priority:** Medium for interview — high in real enterprise production.

---

### 2. Scalability

#### Offset pagination doesn't scale
**Where:** `app/handler/delivery.py` → `List`, `app/repository/delivery.py` → `List`

**The problem:** `OFFSET 10000 LIMIT 50` forces Postgres to scan and discard 10,000 rows before returning 50. Gets slower as offset grows. The response also lacks a total count and next-page cursor.

**The answer:** Switch to cursor-based (keyset) pagination:

```
GET /deliveries?cursor=2024-01-15T10:00:00Z_seed-002&limit=50
```

```sql
SELECT * FROM deliveries
WHERE created_at < $cursor_timestamp
   OR (created_at = $cursor_timestamp AND id < $cursor_id)
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

Response includes `next_cursor` instead of `offset`. Keep offset pagination only for admin UIs with small datasets.

**When to switch:** When list endpoints show up in slow query logs, or offsets regularly exceed a few hundred.

**Priority:** Low at current scale, high at Zipline volume.

---

#### Connection pool tuning
**Where:** `app/database/postgres.py`, `app/config/config.py`

**The problem:** Pool defaults (`MaxOpenConns=25`, `MaxIdleConns=5`) are static. No visibility into whether they're right for your load.

**The answer:** Tune based on metrics:
- **Watch:** `psycopg pool stats` — acquire count, acquire duration, idle conns, total conns
- **Rule of thumb:** `max_connections = (num_pods × pool_size) + overhead` must stay under Postgres `max_connections`
- Start with `pool_size = (2 × CPU cores) + spindle_count` per instance, then adjust based on p99 acquire latency
- If acquire duration spikes, pool is too small. If idle conns stay at max, pool is too large.

**Priority:** Medium — matters once you have multiple pods.

---

#### Missing composite indexes
**Where:** `migrations/001_create_deliveries.sql`

**The problem:** Single-column indexes on `status`, `customer_id`, `created_at`. A common query like `WHERE status = 'pending' AND customer_id = 'cust-100' ORDER BY created_at DESC` can't use one index efficiently — Postgres may scan one index and filter, or do a bitmap scan.

**The answer:** Add composite indexes for your actual query patterns:

```sql
CREATE INDEX idx_deliveries_status_created_at ON deliveries(status, created_at DESC);
CREATE INDEX idx_deliveries_customer_created_at ON deliveries(customer_id, created_at DESC);
```

Run `EXPLAIN ANALYZE` on your top 5 list queries in staging before adding indexes. Don't over-index — each index slows writes.

**Priority:** Medium — add when list queries show up in slow query logs.

---

#### Read replicas
**Where:** Architecture-level — not implemented

**The problem:** All reads and writes hit the same Postgres instance. List traffic can starve write traffic at scale.

**The answer:**
- Route `List` and `GetByID` to read replicas via a separate `pgxpool` pointed at the replica
- Writes always go to primary
- Accept **replication lag** — a delivery created on primary may not appear in list for ~100ms
- For `critical` priority, optionally read-from-primary to avoid stale data
- Use a proxy like PgBouncer or RDS Proxy to manage connection fan-out

**Priority:** Low until read QPS exceeds single-node capacity.

---

### 3. Production operations

#### Graceful shutdown gaps
**Where:** `cmd/api/main.py` (lines ~82–100)

**The problem:** Server calls `Shutdown()` on SIGTERM, which stops accepting new connections and waits for in-flight requests. But in Kubernetes:
- Kube sends SIGTERM and immediately starts routing traffic away — but only if readiness fails
- No readiness flip before shutdown → new requests can arrive during drain
- No tracking of in-flight request count
- DB pool is closed via `defer` after shutdown, but in-flight requests may still need DB

**The answer:**
1. On SIGTERM, **immediately fail `/readyz`** so K8s stops sending traffic
2. Wait for in-flight requests to complete (with a timeout)
3. Then call `server.Shutdown()`
4. Configure `terminationGracePeriodSeconds` and a `preStop` hook with a sleep to let the load balancer deregister the pod
5. Close DB pool only after all requests finish

**Priority:** High for any K8s deployment.

---

#### Health check limitations
**Where:** `app/handler/health.py`

**The problem:** `/readyz` only pings Postgres. Doesn't check operator service, disk space, memory pressure, or migration version.

**The answer:**
- **Liveness (`/healthz`):** Always returns OK if the process is running. K8s restarts if this fails.
- **Readiness (`/readyz`):** Fail when the service can't handle traffic — DB down, dependency unreachable, shutting down, migrations pending.
- Add checks for: DB connectivity, migration version match, downstream operator service (if real), memory below threshold.
- Don't put slow checks in liveness — you'll cause unnecessary restarts.

**Priority:** Medium — current setup works for a demo, not enough for prod.

---

#### No observability
**Where:** `app/middleware/logging.py`, `cmd/api/main.py`

**The problem:** JSON logs exist but no metrics, no distributed tracing, no alerting hooks.

**The answer:** Add in this order:
1. **Metrics** (Prometheus/OpenTelemetry): request count, latency histogram (p50/p99), error rate by endpoint, DB pool stats
2. **Business metrics:** assignment success/failure rate, status transition counts, deliveries by priority
3. **Tracing** (OpenTelemetry): trace ID propagated from `RequestID` middleware through service → repository
4. **Alerting:** p99 latency > 500ms, error rate > 1%, assignment failure spike

Logging is necessary but not sufficient — you can't dashboard or alert on logs alone at scale.

**Priority:** High — first thing you'd add after correctness fixes.

---

#### Configuration management
**Where:** `app/config/config.py`

**The problem:** `dotenv.load_dotenv()` reads a `.env` file. Fine for dev, risky in prod — secrets in files on disk, no rotation, no audit.

**The answer:**
- **Dev:** `.env` file (current approach, fine)
- **Prod:** Environment variables injected by K8s secrets / Vault / AWS Secrets Manager
- Remove `dotenv.load_dotenv()` in production builds (gate on `ENV=development`)
- Validate all config at startup — fail fast if required vars are missing
- Never log `DATABASE_URL` or secrets

**Priority:** Medium — security hygiene for production.

---

### 4. API design

#### Thin error model
**Where:** `app/apperrors/errors.py`, `app/handler/delivery.py` → `writeError`

**The problem:** Errors return `{ "code": "invalid_input", "message": "..." }`. No field-level details, no error IDs for support, no retry guidance.

**The answer:** Evolve to:

```json
{
  "error": {
    "code": "invalid_input",
    "message": "Validation failed",
    "details": [
      { "field": "customer_id", "message": "required" },
      { "field": "priority", "message": "must be standard, express, or critical" }
    ],
    "request_id": "abc-123"
  }
}
```

Include the request ID from middleware for support correlation. Document which codes are retryable (`internal_error` yes, `invalid_input` no).

**Priority:** Low for internal API, high for external/partner API.

---

#### PATCH allows direct status changes
**Where:** `app/handler/delivery.py` → `Update`, `app/service/delivery.py` → `Update`

**The problem:** Clients can `PATCH { "status": "delivered" }` directly, bypassing the proper flow (assign → in_transit → delivered). Also, `POST /cancel` and `PATCH { "status": "cancelled" }` are two paths to the same outcome.

**The answer:**
- Remove `status` from `UpdateDeliveryInput` — force status changes through dedicated endpoints (`/assign`, `/cancel`, `/status`)
- Or validate that status transitions via PATCH require an admin role
- Dedicated endpoints are clearer, auditable, and easier to add side effects (notifications, events)
- PATCH should only update "safe" fields: address, priority, notes

**Priority:** Medium — API clarity and auditability.

---

#### Wrong HTTP status for unavailable operator
**Where:** `app/handler/delivery.py` → `statusFromCode` (line ~215)

**The problem:** `CodeUnavailable` maps to `409 Conflict`. But the operator being busy isn't a conflict with the delivery's state — the delivery is fine, the operator isn't available right now.

**The answer:**
- `409 Conflict` — state conflict (can't cancel an already-delivered delivery) ✅ used correctly elsewhere
- `422 Unprocessable Entity` — request is valid but can't be processed (operator unavailable) ← better fit
- `503 Service Unavailable` — if the operator *service* is down, not just the operator
- `409` is defensible but surprising to API consumers

Change `CodeUnavailable` to return `422`.

**Priority:** Low — cosmetic but shows API design maturity in interview.

---

#### No request body size limits
**Where:** `app/handler/delivery.py` → all handlers using `request body parsing`

**The problem:** A client can send a 1GB JSON body and the server will try to parse it, consuming memory.

**The answer:**

```go
r.Body = Content-Length middleware limit(w, r.Body, 1<<20) // 1MB limit
request body parsing.Decode(&input)
```

Add this in middleware or per-handler. Return `413 Request Entity Too Large` on exceed.

**Priority:** Medium — easy win for production hardening.

---

### 5. Testing strategy

**The problem:** Unit tests with mocks cover happy paths and basic validation. No tests for real DB behavior, concurrency, or API contracts.

**The answer — what to add, in priority order:**

1. **Integration tests** (testcontainers-python): spin up real Postgres, test full create → assign → update → cancel flow. Catches SQL bugs mocks miss.
2. **Concurrency tests**: two threads or async tasks calling `AssignOperator` on the same delivery — assert only one succeeds.
3. **API contract tests**: define expected JSON shapes, test that handler responses match. Prevents accidental breaking changes.
4. **Property-based tests** (hypothesis): generate random transition sequences, assert state machine invariants always hold.

Current tests are a fine start — they prove the author thought about testing. Production needs integration and concurrency coverage.

**Priority:** High for assignment race, medium for the rest.

---

### 6. Enterprise systems thinking (Zipline-specific)

#### Integration with other systems
**The answer:** This API is an order intake layer, not the whole system. In production:
- **Create delivery** → publish `DeliveryCreated` event → warehouse prepares package, fleet planner assigns drone
- **Assign operator** → notify operator app, update fleet management system
- **Status → in_transit** → start customer tracking notifications
- **Status → delivered** → trigger proof-of-delivery, billing, customer survey

Use an **outbox pattern**: write event to `outbox` table in same transaction as the status change, separate worker publishes to message bus (Kafka/SNS). Never call downstream systems synchronously in the request path.

---

#### Mid-flight reroute
**The answer:** Current API can't model this. You'd need:
- A `RerouteDelivery` endpoint or event
- New fields: `original_dropoff_address`, `reroute_reason`, `reroute_count`
- Status might stay `in_transit` while dropoff changes
- Downstream: notify customer, update drone flight plan, log for SLA tracking

Shows the current model is too simple for real drone operations.

---

#### Partial failures
**The answer:** Today if the DB write succeeds but a notification fails, the client gets a 200 but the customer never knows. Fix:
1. **Outbox pattern** — DB write + event insert in one transaction
2. Async worker delivers notifications with retries
3. **Saga/compensation** — if notification fails after N retries, mark delivery as `notification_pending` and alert ops
4. Never do synchronous downstream calls in the HTTP handler

---

#### SLAs for critical priority
**The answer:**
- `critical` deliveries (e.g. medical) need: sub-minute assignment, dedicated operator pool, read-from-primary for consistency, priority queue in assignment worker
- Track and alert on: time-from-create-to-assign, time-from-assign-to-in-transit, end-to-end delivery time
- Current code treats `critical` as just a string label — no differentiated behavior. That's a gap.

---

#### Multi-region deployment
**The answer:**
- Delivery status needs strong consistency on writes (single primary region, or consensus)
- Reads can be regional replicas with lag tolerance
- Operator assignment must be region-aware (assign local operators to local deliveries)
- Cross-region failover: if primary region dies, promote replica — but expect brief inconsistency window
- Current single-Postgres setup doesn't address any of this

---

### Sample strong interview answer

> "The highest-risk issue I'd fix first is the assignment race — `AssignOperator` does a read, an availability check, and a write as separate steps. Under concurrency, two requests could both succeed. I'd wrap that in a transaction with `SELECT FOR UPDATE` or add optimistic locking with a version column.
>
> Second, I'd add observability — request latency histograms and assignment failure metrics — because you can't operate what you can't see.
>
> Third, for enterprise auditability, I'd replace hard deletes with soft deletes and add an outbox table so downstream systems (notifications, fleet management) get reliable events.
>
> I wouldn't add Kafka on day one unless assignment volume justifies async processing. The transaction fix is a half-day change; the outbox is a week."

</details>

## License

MIT — for personal interview preparation.
