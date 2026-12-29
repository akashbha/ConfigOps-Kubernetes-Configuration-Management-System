# ConfigOps / ConfigShop — Automated Kubernetes Configuration Management

**Project 18 | Academic DevOps Project | Branch: `anmol` (ConfigShop upgrade)**

---

## 1. Overview & Real-World Problem

**ConfigOps** demonstrates how to manage changing application behavior across **development (`dev`)**, **testing (`test`)**, and **production simulation (`prod`)** Kubernetes environments **without editing source code or rebuilding Docker images**.

To make configuration changes visibly meaningful, the application is **ConfigShop** — a lightweight, dependency-free simulated e-commerce storefront whose pricing, product catalogue visibility, payment provider mode, recommendation feature flag, maintenance screen, logging verbosity, and error detail level are all driven externally by Kubernetes `ConfigMaps` and `Secrets`, automated with **Ansible** and **Jinja2**.

> **Important:** E-commerce products and payments are simulated for academic demonstration. `prod` is a simulated namespace inside local Minikube, not a live customer-facing store.

---

## 2. What Actually Changes Across Environments

| Capability | `dev` ([dev.yml](ansible/env/dev.yml)) | `test` ([test.yml](ansible/env/test.yml)) | `prod` ([prod.yml](ansible/env/prod.yml)) |
|---|---|---|---|
| **Storefront name** | `ConfigShop Dev` | `ConfigShop Test` | `ConfigShop` |
| **Catalog mode** (`CATALOG_MODE`) | `sample` (6 items incl. Beta watch) | `test` (5 items incl. QA mouse) | `live` (4 approved items only) |
| **Discount** (`DISCOUNT_PERCENTAGE`) | `50%` (₹2,000 → ₹1,000) | `20%` (₹2,000 → ₹1,600) | `10%` (₹2,000 → ₹1,800) |
| **Payment provider** (`PAYMENT_PROVIDER`) | `mock` (dev simulation) | `sandbox` (test gateway) | `live-sim` (live-mode simulation) |
| **Recommendations flag** (`FEATURE_RECOMMENDATION`) | `'true'` (shown) | `'true'` (shown) | `'false'` (hidden until approved) |
| **Maintenance mode** (`MAINTENANCE_MODE`) | `'false'` (toggleable) | `'false'` (toggleable) | `'false'` (toggleable) |
| **Debug mode** (`DEBUG_MODE`) | `'true'` | `'false'` | `'false'` (enforced) |
| **Log level** (`LOG_LEVEL`) | `DEBUG` | `INFO` | `WARNING` |
| **Error responses** | Detailed (JSON `debug` object) | Controlled (`code` + `REF-XXXXXX`) | User-friendly (no internals) |
| **Kubernetes replicas** | `1` | `2` | `3` |
| **Same container image** | `config-app:1.0` | `config-app:1.0` | `config-app:1.0` |

### Real-World Problems Solved

1. **Change business offers without rebuilding** — Edit `discount_percentage: '30'` in [ansible/env/prod.yml](ansible/env/prod.yml) and run Ansible: Wireless Headphones update from ₹1,800 (10% off) to ₹1,400 (30% off) with the **exact same Docker image**.
2. **Release risky features safely (Feature Flags)** — Keep `feature_recommendation: 'true'` in `dev`/`test` and `'false'` in `prod` until QA approves.
3. **Emergency maintenance** — Flip `maintenance_mode: 'true'` to show the maintenance banner and reject `POST /api/checkout` with HTTP `503` while keeping `/ready` at `200 OK` so Kubernetes continues serving the maintenance page instead of dropping connections.
4. **Isolate credentials per environment** — `DB_PASSWORD` and `API_KEY` are injected via Kubernetes Secrets (`no_log: true`, `stdin`) and never exposed by the API or UI.
5. **Prevent manual errors & bad configs** — Ansible + Jinja2 validate config before touching the cluster (e.g., rejecting `discount_percentage: '150'`, `debug_mode: 'true'` in `prod`, or `payment_provider: mock` in `prod`).

---

## 3. Architecture & Endpoints

```mermaid
flowchart TD
  G["Git Repository (app, env YAML, Jinja2, Ansible)"] --> B["Docker Build: config-app:1.0"]
  G --> V["Environment YAML (dev.yml, test.yml, prod.yml)"]
  V --> A["Ansible Playbook + Validation + Jinja2"]
  S["Shell Env Credentials (CONFIGOPS_* vars)"] --> A
  A --> K["Kubernetes Cluster (Minikube)"]
  B --> R["Container Registry (Docker Hub / GHCR, optional)"]
  R -.-> K
  K --> N1["dev (1 pod, 50% off, mock, recs ON)"]
  K --> N2["test (2 pods, 20% off, sandbox, recs ON)"]
  K --> N3["prod (3 pods, 10% off, live-sim, recs OFF)"]
  N1 --> D1["http://localhost:8081"]
  N2 --> D2["http://localhost:8082"]
  N3 --> D3["http://localhost:8083"]
```

| Endpoint | Method | Purpose |
|---|---|---|
| `/` | `GET` | ConfigShop storefront + runtime ConfigMap/Secret panel |
| `/api/catalog` | `GET` | Filtered product catalog, discounted prices, recommendations |
| `/api/checkout` | `POST` | Simulated server-side checkout (`503` in maintenance mode, env-aware errors) |
| `/api/config` | `GET` | Public ConfigMap values, secret presence booleans only, pod/image metadata, level-filtered logs |
| `/health` | `GET` | Liveness probe (`200 OK`) |
| `/ready` | `GET` | Readiness probe (`200 OK` or `503` on invalid config / missing secrets; stays `200` during maintenance) |

---

## 4. Fault Tolerance & Failure Recovery

| Failure scenario | What happens | How to recover |
|---|---|---|
| **Container crashes / pod deleted** | Kubernetes restarts the container or creates a replacement pod. With 3 `prod` replicas, the store stays available; `dev` (1 replica) briefly interrupts. | Automatic (Kubernetes self-healing) |
| **Invalid config (e.g. `discount_percentage: '150'`)** | `ansible/deploy.yml` rejects the change before mutating Kubernetes; `app.py` `/ready` also rejects invalid runtime values. | Fix YAML or roll back with [ansible/rollback.yml](ansible/rollback.yml) |
| **Bad historical config deployed** | Previous non-secret ConfigMap settings can be restored from Git while keeping live Secrets intact. | `ansible-playbook -i ansible/inventory.ini ansible/rollback.yml -e target=prod -e config_revision=<SHA>` |
| **Defective Docker image (`config-app:2.0` bugs/crashes)** | Restarting keeps running the buggy code, so roll back to the previous working tag (`1.0`), then fix and rebuild. | `ansible-playbook -i ansible/inventory.ini ansible/rollback_image.yml -e target=test -e image_tag=1.0` (or omit `image_tag` for `kubectl rollout undo`) |
| **Corrupted image file** | Local image cannot load or verify. | Pull a verified copy from a container registry (Docker Hub / GHCR) using `-e image_repo=<registry>/config-app -e image_pull_policy=Always`, or rebuild from GitHub source |

---

## 5. Folder Structure

```text
ConfigOps-Kubernetes-Configuration-Management-System/
├── .env.example                     # Placeholder env variable names (no values)
├── .github/workflows/ci.yml         # Unit tests, Ansible checks, Docker smoke test
├── Makefile                         # Execution shortcuts (or scripts/ops.sh)
├── ansible/
│   ├── deploy.yml                   # Validation, Jinja2 render, Secret & rollout
│   ├── rollback.yml                 # Historical Git ConfigMap rollback (keeps Secret)
│   ├── rollback_image.yml           # Defective container image rollback
│   ├── env/{dev,test,prod}.yml      # Environment-specific ConfigShop settings
│   └── templates/*.j2               # ConfigMap, Deployment (versioned image), Service
├── app/
│   ├── app.py                       # Dependency-free WSGI backend (ConfigShop API)
│   ├── products.json                # Sample product catalog (INR pricing + env visibility)
│   ├── Dockerfile                   # Non-root (10001:10001) python:3.12-slim + Gunicorn
│   ├── static/                      # White storefront UI, IBM Plex fonts, real product photos
│   └── tests/test_app.py            # 11 backend, pricing, checkout & security tests
├── docs/
│   ├── demo-and-testing.md          # Viva demo script & acceptance checklist
│   ├── team-git-guide.md            # Team Git workflow
│   └── screenshots/                 # Legacy v1.0 baseline dashboard captures
├── k8s/
│   ├── namespaces.yaml
│   └── manual-demo/                 # Isolated dev-only manual YAML example
├── scripts/
│   ├── compare.py                   # Side-by-side comparison of dev/test/prod YAML
│   ├── credentials.sh               # Safe shell credential generator (source in bash)
│   ├── ops.sh                       # Wrapper script for setups without make
│   └── status.sh                    # Cluster inspection without exposing Secrets
└── tests/test_manifests.py          # 9 Jinja2 template, checksum & YAML contract tests
```

---

## 6. Quick Start

### Automated tests (works anywhere with Python 3.12+)

```bash
python -m unittest discover -s app/tests -v   # 11 tests
python -m unittest discover -s tests -v       # 9 tests
python scripts/compare.py
```

### Local preview without Docker/Kubernetes

Run `dev`, `test`, or `prod` locally on different ports (set `PORT` env var):

```bash
# Dev (50% off, sample catalog, mock payment, recs ON, DEBUG logs)
PORT=8081 APP_ENV=dev APP_NAME="ConfigShop Dev" DEBUG_MODE=true LOG_LEVEL=DEBUG \
  CATALOG_MODE=sample DISCOUNT_PERCENTAGE=50 PAYMENT_PROVIDER=mock \
  FEATURE_RECOMMENDATION=true MAINTENANCE_MODE=false \
  DB_PASSWORD=demo-only API_KEY=demo-only python3 app/app.py
```

### Build & Deploy to Minikube (Linux / WSL2)

```bash
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r ansible/requirements.txt

make check
make build            # Builds config-app:1.0
make cluster-start
make image-load

source scripts/credentials.sh dev
source scripts/credentials.sh test
source scripts/credentials.sh prod

make deploy-all
unset CONFIGOPS_DEV_DB_PASSWORD CONFIGOPS_DEV_API_KEY \
      CONFIGOPS_TEST_DB_PASSWORD CONFIGOPS_TEST_API_KEY \
      CONFIGOPS_PROD_DB_PASSWORD CONFIGOPS_PROD_API_KEY

make port-forward     # http://localhost:8081 (dev) | 8082 (test) | 8083 (prod)
```

### Image Version Rollback Example (Test Environment)

```bash
# Deploy a new tag (e.g. a defective config-app:2.0-bad loaded into Minikube)
ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=test -e image_tag=2.0-bad

# Roll back to previous stable Deployment revision:
make rollback-image ENV=test

# Or roll back atomically to a specific known-good image tag:
make rollback-image ENV=test IMAGE_TAG=1.0
```

See [docs/demo-and-testing.md](docs/demo-and-testing.md) for the complete viva walkthrough and acceptance tests.

---

## 7. Security & Limitations

- Non-root container (`10001:10001`), read-only root filesystem, `drop: [ALL]` capabilities, `automountServiceAccountToken: false`, strict CSP (`default-src 'self'`).
- Secret values are never logged, committed, or serialized by `/api/config` or `/api/checkout`.
- Both `app.py` and `ansible/deploy.yml` block `DEBUG_MODE=true` and `PAYMENT_PROVIDER=mock` in `prod`, and reject `DISCOUNT_PERCENTAGE` outside `'0'`–`'90'`.
- Screenshots in `docs/screenshots/` capture the original v1.0 runtime dashboard baseline prior to the ConfigShop storefront upgrade; re-capture from Minikube after deploying `anmol`.
- Note on historical Git rollback: `ansible/rollback.yml` validates loaded YAML against the ConfigShop schema, so roll back to commits that share this schema (not pre-ConfigShop commits).
- Container registry recovery (Docker Hub / GHCR) is supported via `-e image_repo=... -e image_pull_policy=Always` and is not pushed automatically by CI to avoid storing registry credentials.
