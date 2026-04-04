# Phase 3: Matchmaking & Data Pipeline - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-04
**Phase:** 03-matchmaking-data-pipeline
**Areas discussed:** Matchmaker vs game-manager split, Database schema & persistence, Elasticsearch sync strategy, Opening book & tablebase integration

---

## Matchmaker vs Game-Manager Split

### Q1: How should matchmaker relate to game-manager?

| Option | Description | Selected |
|--------|-------------|----------|
| Matchmaker orchestrates, game-manager becomes library | New matchmaker imports game-manager logic as module. One service, not two. | ✓ |
| Separate matchmaker + game-manager services | Two services, matchmaker sends configs to game-manager via REST. | |
| Extend game-manager with matchmaker logic | No new service, add pairing to game-manager directly. | |

**User's choice:** Matchmaker orchestrates, game-manager becomes library

### Q2: Concurrent games?

| Option | Description | Selected |
|--------|-------------|----------|
| Multiple concurrent games | N games via asyncio tasks. Different pairs play simultaneously. | ✓ |
| One game at a time | Sequential like Phase 2. | |

**User's choice:** Multiple concurrent games

### Q3: Engine availability handling?

| Option | Description | Selected |
|--------|-------------|----------|
| Engine pool with busy/free tracking | Track which engines are in games. Only pair free engines. | ✓ |
| Fixed concurrent game slots | Configure N game slots, fill from queue. | |

**User's choice:** Engine pool with busy/free tracking

---

## Database Schema & Persistence

### Q1: PostgreSQL table design?

| Option | Description | Selected |
|--------|-------------|----------|
| Normalized: games + moves tables | Separate tables, FK from moves to games. Enables per-move queries. | ✓ |
| Games table + JSONB moves column | Single table, JSONB for moves. Simpler but slower analytics. | |

**User's choice:** Normalized: games + moves tables

### Q2: When to persist?

| Option | Description | Selected |
|--------|-------------|----------|
| On game completion | Batch insert game + all moves in one transaction. | ✓ |
| Per-move streaming | Insert moves as they happen. Survives crashes. | |

**User's choice:** On game completion

### Q3: DB access pattern?

| Option | Description | Selected |
|--------|-------------|----------|
| Direct from matchmaker | SQLAlchemy async + asyncpg directly. No extra service. | ✓ |
| Separate game-recorder service | Dedicated service for DB writes. | |

**User's choice:** Direct from matchmaker

---

## Elasticsearch Sync Strategy

### Q1: Sync mechanism?

| Option | Description | Selected |
|--------|-------------|----------|
| Background async worker in matchmaker | Async task after PG write. In-memory queue with retry. | ✓ |
| Separate sync service | Dedicated service polls PG or uses LISTEN/NOTIFY. | |
| Periodic batch sync | Cron job every N minutes. | |

**User's choice:** Background async worker in matchmaker

### Q2: What gets indexed in ES?

| Option | Description | Selected |
|--------|-------------|----------|
| Games + aggregation fields | Game-level only: names, result, termination, ECO, avg eval. Moves stay in PG. | ✓ |
| Full game + moves | Everything including all moves. Larger index. | |

**User's choice:** Games + aggregation-friendly fields

---

## Opening Book & Tablebase Integration

### Q1: Opening book format?

| Option | Description | Selected |
|--------|-------------|----------|
| Polyglot .bin parsed by matchmaker | python-chess built-in support. Random opening lines. K8s volume mount. | ✓ |
| PGN opening book | Human-readable but no standard weighted selection. | |
| Both formats | More flexible but more code. | |

**User's choice:** Polyglot .bin parsed by matchmaker

### Q2: Syzygy tablebase mounting?

| Option | Description | Selected |
|--------|-------------|----------|
| K8s hostPath volume, UCI SyzygyPath per engine | Download 5-piece tables to host. Mount via hostPath. Set UCI option. | ✓ |
| PersistentVolume with init container | PVC with download on first start. More K8s-native. | |
| Skip tablebases for now | Defer to v2. | |

**User's choice:** K8s hostPath volume, UCI SyzygyPath per engine

---

## Claude's Discretion

- SQLAlchemy model design and Alembic migration structure
- ES index mapping specifics
- Async queue implementation for ES sync
- Polyglot book selection algorithm
- Matchmaker REST endpoints
- Syzygy download/staging process
- Engine pool concurrency primitives

## Deferred Ideas

None — discussion stayed within phase scope
