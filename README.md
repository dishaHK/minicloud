# MiniCloud

![CI](https://github.com/dishaHK/minicloud/actions/workflows/ci.yml/badge.svg)

A mini cloud platform inspired by Linode: a REST API to manage virtual machine records, per-server billing, and a web dashboard. Built with **FastAPI, PostgreSQL, SQLAlchemy, Docker and GitHub Actions**.

## Screenshots

![Login](docs_screenshots/01-login.png)

| Overview | New server wizard |
|---|---|
| ![Overview](docs_screenshots/02-overview.png) | ![New server](docs_screenshots/03-new-server.png) |

| Servers | Billing |
|---|---|
| ![Servers](docs_screenshots/04-servers.png) | ![Billing](docs_screenshots/05-billing.png) |

| Activity timeline | Light mode |
|---|---|
| ![Activity](docs_screenshots/06-activity.png) | ![Light mode](docs_screenshots/07-light-mode.png) |

## Features

- **Web dashboard** at `/`: create an account, create, start, stop and delete servers, view history and costs
- **Lifecycle state machine**: `provisioning -> running -> stopping -> stopped -> booting -> running`; invalid actions return `409`
- **Billing**: hourly price per plan, running time tracked from audit events, cost so far and monthly estimate
- **Security**: hashed API keys, per-user data isolation, strict input validation, rate limiting
- **Ops**: Docker Compose (API + PostgreSQL), GitHub Actions CI running pytest on every push

## Run it

```bash
git clone https://github.com/dishaHK/minicloud.git
cd minicloud
docker compose up --build
```

- Dashboard: http://localhost:8000
- API docs: http://localhost:8000/docs

> These links work on your own computer after you start the app.

### Run tests locally

```bash
python -m venv .venv
.venv\Scripts\activate        # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest -v
```

## Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/` | No | Web dashboard |
| POST | `/keys` | No | Create an API key (returned once, stored hashed) |
| POST | `/instances` | Yes | Create an instance (starts as `provisioning`) |
| GET | `/instances` | Yes | List with `page`, `page_size`, `region`, `status` |
| GET | `/instances/{id}` | Yes | Get one instance |
| PATCH | `/instances/{id}` | Yes | Update `name` and/or `plan` |
| DELETE | `/instances/{id}` | Yes | Delete an instance |
| POST | `/instances/{id}/start` | Yes | Start a stopped instance |
| POST | `/instances/{id}/stop` | Yes | Stop a running instance |
| GET | `/instances/{id}/events` | Yes | Audit log of actions on the instance |
| GET | `/billing/usage` | Yes | Hours running, cost so far and monthly estimate per instance |
| GET | `/health` | No | Health check (also checks the database) |

Errors use one format: `{"error": "Not Found", "detail": "Instance not found"}`.

## Architecture

```
Browser dashboard (static HTML + JS)
        |  fetch + X-API-Key
        v
FastAPI (rate limiter -> auth -> validation -> routers)
   |            |                    |
   |       state machine        billing (reads events)
   v            |                    |
SQLAlchemy ORM <-- background task (provisioning -> running)
   |
PostgreSQL (api_keys, instances, events)
```

- **Routers** handle HTTP, **schemas** (Pydantic) validate input and shape output, **models** (SQLAlchemy) define tables.
- **Billing** is derived from the `events` audit table: running time starts at `status:running` and ends at `stop`. Cost = hours x plan rate.
- **Config** comes from environment variables, so the same code runs on SQLite locally and Postgres in Docker and CI.

## Design decisions

- **API keys are stored as SHA-256 hashes.** A leaked database does not leak working keys.
- **Tenant isolation.** Every query filters by the owning key. Another user's resource returns `404`, not `403`, so its existence is not revealed.
- **Row locking.** Start and stop use `SELECT ... FOR UPDATE`, so two concurrent requests cannot both pass the state check.
- **Server-controlled status.** Clients cannot set `status`; it only changes through the state machine.
- **No innerHTML in the dashboard.** All text is inserted with DOM text nodes, which prevents XSS.

## Known limitations and next steps

- Deleting an instance deletes its events, so its past usage disappears from billing. A production version would keep a separate usage ledger.
- Plan changes apply the new rate to the whole running history.
- Next: Alembic migrations, Redis-backed rate limiting for multiple replicas, a real job queue, key revocation.