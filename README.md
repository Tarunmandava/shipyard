# Shipyard
![CI](https://github.com/Tarunmandava/shipyard/actions/workflows/ci.yml/badge.svg)
A small online shop run as a production-style platform. Built in public over 8 weeks
toward AWS EKS, Terraform, GitOps (ArgoCD), SLO monitoring and chaos testing.

## Architecture (Week 1)

Browser → nginx (frontend, :8080) → orders → catalogue
                                          → payments

Each service is Python/FastAPI with its own PostgreSQL database, in a multi-stage,
non-root Docker image.

| Service   | Port | Does |
|-----------|------|------|
| frontend  | 8080 | Shop page; nginx reverse proxy to the APIs |
| catalogue | 8001 | Products |
| orders    | 8002 | Places orders; calls catalogue and payments (2 s timeouts) |
| payments  | 8003 | Fake card processor with chaos switches |

## Run it

```bash
docker compose up --build -d
```
Open http://localhost:8080

Chaos: `PAYMENTS_FAIL_RATE=0.5 docker compose up -d payments`

## Tests

21 pytest tests across the three services: `cd services/<name> && pytest`