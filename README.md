# Network Route Optimization API

A REST API that stores a network of nodes and latency-weighted links, finds the
lowest-latency route between two nodes, and keeps a history of route queries.

Built with Python 3.12, FastAPI and SQLAlchemy 2.

## Run it

Needs Python 3.11 or newer.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is on http://localhost:8000 and interactive documentation (Swagger UI)
on http://localhost:8000/docs.

Data is stored in a local SQLite file (`routes.db`) by default. To use MySQL,
install a driver (`pip install pymysql`) and set `DATABASE_URL`, for example
`mysql+pymysql://user:password@localhost:3306/routes`.

## Endpoints

| Method | Path | Purpose | Success | Errors |
|---|---|---|---|---|
| POST | `/nodes` | Add a node | 201 | 400 name missing, invalid or duplicate |
| GET | `/nodes` | List nodes | 200 | |
| DELETE | `/nodes/{id}` | Delete a node and its edges | 204 | 404 |
| POST | `/edges` | Add an edge | 201 | 400 missing field, latency ≤ 0, duplicate, unknown node, self-loop |
| GET | `/edges` | List edges | 200 | |
| DELETE | `/edges/{id}` | Delete an edge | 204 | 404 |
| POST | `/routes/shortest` | Lowest-latency route | 200 | 400 unknown node, 404 no path |
| GET | `/routes/history` | Past route queries | 200 | 400 invalid filter |
| GET | `/health` | Liveness check | 200 | |

Every error has the same shape: `{"error": "message"}`.

### Example

```bash
curl -X POST localhost:8000/nodes -H 'Content-Type: application/json' -d '{"name": "ServerA"}'
curl -X POST localhost:8000/nodes -H 'Content-Type: application/json' -d '{"name": "ServerB"}'
curl -X POST localhost:8000/nodes -H 'Content-Type: application/json' -d '{"name": "ServerD"}'

curl -X POST localhost:8000/edges -H 'Content-Type: application/json' \
  -d '{"source": "ServerA", "destination": "ServerB", "latency": 12.5}'
curl -X POST localhost:8000/edges -H 'Content-Type: application/json' \
  -d '{"source": "ServerB", "destination": "ServerD", "latency": 10.9}'

curl -X POST localhost:8000/routes/shortest -H 'Content-Type: application/json' \
  -d '{"source": "ServerA", "destination": "ServerD"}'
# {"total_latency": 23.4, "path": ["ServerA", "ServerB", "ServerD"]}

curl 'localhost:8000/routes/history?source=ServerA&limit=10&date_from=2026-02-20'
```

### History filters

All optional and combinable: `source`, `destination`, `limit` (default 100,
maximum 1000), `date_from`, `date_to`.

Dates are ISO 8601. A plain date covers the whole day, so
`date_from=2026-02-20&date_to=2026-02-20` returns everything on 20 February.
A datetime (`2026-02-20T14:30:00Z`) is an exact, inclusive bound. Datetimes
without a timezone are read as UTC.

## Design

```
app/
  main.py        the web layer: endpoints and error replies
  services.py    the business rules
  graph.py       Dijkstra's algorithm, plain Python
  models.py      database tables
  schemas.py     request and response shapes
  errors.py      our own error types
  database.py    database connection and per-request session
```

- **Three layers.** `main.py` only receives requests and sends replies.
  `services.py` holds the rules and raises plain errors that know nothing about
  HTTP; `main.py` turns those into status codes. `models.py` is the database.
- **Algorithm.** Dijkstra with a heap, `O((V + E) log V)`. It is correct here
  because latency is always above zero. It has no database or framework code,
  so it can be reused and tested on its own.
- **Duplicates.** Node names and edges are checked in code for a clear message,
  and also protected by unique constraints in the database, so two simultaneous
  requests cannot create a duplicate.
- **History is a log.** It stores node names, not foreign keys, so records stay
  intact after a node is deleted.

## Assumptions

The specification leaves these open; this is what the implementation does.

1. **Edges are one-way.** `source → destination` does not imply the reverse.
   Add a second edge for a two-way link.
2. **An edge from a node to itself is rejected** (400).
3. **Node names are trimmed and case-sensitive**, 1–255 characters.
4. **A route from a node to itself** returns `total_latency: 0` and a one-node path.
5. **Which queries are recorded.** Successful queries and "no path" queries
   (with `total_latency: null` and an empty path) are recorded. Requests rejected
   with 400 are not.
6. **History is returned newest first**, so `limit=10` means the latest ten.
7. **Deleting a node deletes its edges**; history is kept.
8. **Validation errors return 400**, as the specification asks, not FastAPI's
   default 422.
9. **`total_latency` is rounded to 6 decimal places** to hide floating-point noise.

## What I would add for production

- Automated tests (pytest) for the algorithm and every endpoint.
- Database migrations (Alembic) in place of creating tables at startup.
- Keeping the graph in memory, refreshed when nodes or edges change, so that
  not every query reads all edges.
- Pagination on the history and list endpoints.
- Authentication, rate limiting, logging and metrics.
