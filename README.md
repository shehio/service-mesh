# Chess Engine Arena

Chess engines (Stockfish, Lc0, Ethereal, GNU Chess, and Arasan) play each other nonstop on a local Kubernetes cluster behind an Istio service mesh. A matchmaker runs the games, PostgreSQL stores them, an analyzer rates the engines and names the openings, and a REST API and web dashboard show the results.

This is the `master` branch. The `main` branch holds a separate, earlier version written in Go.

## Prerequisites

- Docker, k3d, kubectl, Helm, istioctl, Skaffold, and jq
- About 6 GB of free memory for the cluster

## Running

```bash
make up                    # k3d cluster, Istio, PostgreSQL, and Elasticsearch
make helm-deps             # package the shared Helm chart into each service chart
skaffold run               # build the images and deploy every service
make apply-phase5-routes   # route the API and dashboard through the gateway
```

If `make up` warns that the PostgreSQL secret is not in `chess-services` yet, run it again once PostgreSQL is ready. It is safe to repeat.

The gateway listens on http://localhost:8080: the dashboard is at `/` and the API is under `/api/v1`, for example `/api/v1/games` and `/api/v1/standings`. If that port does not answer, run `kubectl port-forward -n istio-system svc/chess-gateway-istio 18080:80` and use http://localhost:18080.

`make status` shows the pods, `make smoke-phase5` checks the endpoints, `make help` lists the other targets, and `make down` deletes the cluster and its data.

## Database Migrations

The matchmaker runs `alembic upgrade head` in an init container each time it starts, so a deploy brings the tables up to date. `make db-migrate` runs the same command by hand in the running matchmaker pod. The migrations live in `services/matchmaker/alembic/versions`.

## Tests

Each Python service has its own environment:

```bash
cd services/matchmaker     # or services/api, services/analyzer
uv sync --extra dev
uv run pytest
```

For the dashboard, run `npm install` and `npm test` in `services/dashboard`.
