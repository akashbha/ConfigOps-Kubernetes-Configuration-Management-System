# ConfigOps — Automated Kubernetes Configuration Management System

**Project 18 | Academic DevOps Project | 3-Member Team**

---

## 1. Project Title and Abstract

**ConfigOps — Automated Kubernetes Configuration Management System** demonstrates clean separation between application code and environment-specific configuration using **Docker**, **Kubernetes** (`ConfigMaps` and `Secrets`), and **Ansible** (`Jinja2` templates). A single immutable container image (`config-app:1.0`) is built once and deployed across isolated **development (`dev`)**, **testing (`test`)**, and **production simulation (`prod`)** Kubernetes namespaces. A lightweight web dashboard and JSON API report the live configuration injected into the responding pod and masked credential presence without ever exposing sensitive values.

## 2. Problem Statement

Traditional deployments often bake environment-specific settings (hostnames, debug flags, log levels, credentials) into source code or build separate container images per environment. This causes configuration drift, accidental production debug exposure, secret leakage in version control, and slow rebuild cycles when only configuration changes.

## 3. Objectives

- Build **one reusable Docker image** (`config-app:1.0`) and deploy it unchanged across `dev`, `test`, and `prod`.
- Separate non-secret settings (`ConfigMap`) from sensitive credentials (`Secret`) in Kubernetes.
- Automate manifest validation, Jinja2 rendering, Secret management, and rolling deployments with Ansible.
- Trigger automatic pod replacement whenever environment variables change via ConfigMap checksum and Secret revision annotations.
- Provide a read-only dashboard displaying live pod configuration, health/readiness probes, masked secret indicators, and an environment comparison matrix.
- Validate configuration updates, feature flags, secret rotation, pod self-healing, scaling, Git-based rollback, and invalid configuration rejection.

## 4. Technology Stack

| Layer | Technology | Role |
|---|---|---|
| Application | Python 3.12+ WSGI, Gunicorn 23.0.0 | Dependency-free web API, probes (`/health`, `/ready`), and dashboard |
| Frontend | HTML5, CSS3, Vanilla JS, SVG | Responsive dark-mode runtime dashboard with environment matrix |
| Containerization | Docker (`python:3.12-slim`) | Single non-root (`10001:10001`) reusable container image (`config-app:1.0`) |
| Orchestration | Kubernetes (Minikube + `kubectl`) | Namespaces (`dev`, `test`, `prod`), ConfigMaps, Secrets, Deployments, Services |
| Automation | Ansible Core + Jinja2 + PyYAML | Pre-deploy validation, dynamic manifest rendering, rollout orchestration, rollback |
| CI & Testing | Python `unittest`, GitHub Actions | Unit tests, Jinja2/YAML contract tests, Ansible syntax/offline checks, Docker smoke test |

## 5. System Architecture

```mermaid
flowchart TD
  G["Git Repository (app, env YAML, Jinja2, Ansible)"] --> B["Docker Build: config-app:1.0"]
  G --> V["Environment YAML (dev.yml, test.yml, prod.yml)"]
  V --> A["Ansible Playbook + Jinja2 Templates"]
  S["Shell Env Credentials (CONFIGOPS_* vars)"] --> A
  A --> K["Kubernetes Cluster (Minikube)"]
  B --> K
  K --> N1["Namespace: dev (1 pod)"]
  K --> N2["Namespace: test (2 pods)"]
  K --> N3["Namespace: prod (3 pods)"]
  N1 --> D1["Dashboard http://localhost:8081"]
  N2 --> D2["Dashboard http://localhost:8082"]
  N3 --> D3["Dashboard http://localhost:8083"]
```

### Multi-Environment Architecture

```mermaid
flowchart LR
  IMG["Single Image: config-app:1.0"] --> DEV["dev namespace (1 replica, DEBUG, debug=true)"]
  IMG --> TEST["test namespace (2 replicas, INFO, debug=true)"]
  IMG --> PROD["prod namespace (3 replicas, WARNING, debug=false)"]
  DEV --- DCM["app-config + app-secret"]
  TEST --- TCM["app-config + app-secret"]
  PROD --- PCM["app-config + app-secret"]
```

## 6. Project Folder Structure

```text
ConfigOps-Kubernetes/
├── .env.example                     # Placeholder env variable names (no values)
├── .github/workflows/ci.yml         # Automated CI pipeline
├── .gitignore                       # Excludes .venv, generated manifests, secrets
├── Makefile                         # Simple execution shortcuts (or use scripts/ops.sh)
├── README.md                        # Complete project guide
├── ansible/
│   ├── deploy.yml                   # Validation, Jinja2 rendering, Secret & rollout playbook
│   ├── rollback.yml                 # Historical Git config rollback playbook
│   ├── inventory.ini                # Local Ansible inventory
│   ├── requirements.txt             # Ansible Core dependency pin
│   ├── env/
│   │   ├── dev.yml                  # Development configuration
│   │   ├── test.yml                 # Testing configuration
│   │   └── prod.yml                 # Production simulation configuration
│   └── templates/
│       ├── configmap.yml.j2         # ConfigMap template
│       ├── deployment.yml.j2        # Deployment template with checksum/revision annotations
│       └── service.yml.j2           # ClusterIP Service template
├── app/
│   ├── .dockerignore
│   ├── Dockerfile                   # Non-root python:3.12-slim + Gunicorn container
│   ├── app.py                       # WSGI backend (/api/config, /health, /ready, static)
│   ├── requirements.txt             # Gunicorn runtime dependency
│   ├── static/
│   │   ├── app.js                   # Dashboard polling and DOM updates
│   │   ├── favicon.svg              # SVG brand icon
│   │   ├── index.html               # Dashboard UI
│   │   └── style.css                # Responsive styling
│   └── tests/test_app.py            # Backend & security unit tests
├── docs/
│   ├── demo-and-testing.md          # Acceptance test checklist and observed results
│   ├── team-git-guide.md            # Team Git workflow, PR checklist, and issues
│   └── screenshots/                 # Live dashboard screenshots
├── k8s/
│   ├── README.md                    # Warning: manual manifests are educational only
│   ├── namespaces.yaml              # Namespace definitions
│   └── manual-demo/                 # Isolated dev-only static YAML examples
├── scripts/
│   ├── compare.py                   # Side-by-side comparison of tracked env YAML
│   ├── credentials.sh               # Safe credential generator/prompter (source in bash)
│   └── status.sh                    # Cluster inspection without exposing Secret values
└── tests/test_manifests.py          # Jinja2 template & YAML contract tests
```

## 7. Component Responsibilities

- **`app/`**: Serves the dashboard UI and JSON endpoints (`/api/config`, `/health`, `/ready`, `/favicon.ico`), validates runtime configuration, and guarantees Secret values are never serialized or logged.
- **`ansible/`**: Acts as the single source of truth for automated deployments. Validates inputs, renders non-secret YAML into `ansible/generated/<env>/`, manages Secrets over `stdin` with `no_log: true`, and injects pod template annotations for automatic rolling updates.
- **`k8s/`**: Provides educational static manifests for manual `dev` testing (`k8s/manual-demo/`), intentionally separated from Ansible automation.
- **`scripts/`**: Supplies operator utilities for credential generation (`credentials.sh`), environment diffing (`compare.py`), and safe cluster status inspection (`status.sh`).
- **`tests/` & `.github/`**: Enforces application correctness, template rendering contracts, YAML validity, and Docker smoke checks.

## 8. Complete Execution Flow

```mermaid
flowchart LR
  S1["1. Build config-app:1.0"] --> S2["2. Load image into Minikube"]
  S2 --> S3["3. Source scripts/credentials.sh"]
  S3 --> S4["4. Run ansible/deploy.yml"]
  S4 --> S5["5. Rollout pods across dev/test/prod"]
  S5 --> S6["6. Port-forward 8081/8082/8083"]
  S6 --> S7["7. Inspect dashboards and run tests"]
```

## 9. Prerequisites and Setup

Required tools:
- **Linux / Ubuntu or WSL2 Bash**
- **Python 3.12+** (with `python3-venv`)
- **Git**, **Docker**, **kubectl**, **Minikube**
- **Ansible Core** (`>=2.18,<2.21`) inside `.venv`

Clone the repository and set up the virtual environment:

```bash
git clone https://github.com/akashbha/ConfigOps-Kubernetes-Configuration-Management-System.git
cd ConfigOps-Kubernetes-Configuration-Management-System

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r ansible/requirements.txt

make check
# Or without make installed:
bash scripts/ops.sh check
```

## 10. Application Execution (Local Preview)

Run without Docker or Kubernetes using Python's built-in WSGI server:

```bash
APP_ENV=dev \
APP_NAME="ConfigOps Development" \
APP_VERSION=1.0 \
LOG_LEVEL=DEBUG \
DEBUG_MODE=true \
FEATURE_FLAG=true \
DB_HOST=dev-db \
DB_PASSWORD=demo-only \
API_KEY=demo-only \
python3 app/app.py
```

Open `http://127.0.0.1:5000`. Press `Ctrl+C` to stop. Note: `/ready` returns `503` if `DB_PASSWORD` or `API_KEY` are missing or if `APP_ENV=prod` with `DEBUG_MODE=true`.

## 11. Docker Build and Execution

Build the single reusable image:

```bash
make build
# Equivalent: docker build -t config-app:1.0 ./app
```

Run locally with demonstration environment variables:

```bash
docker run -d --rm --name configops-smoke -p 127.0.0.1:5000:5000 \
  -e APP_ENV=dev -e APP_NAME="ConfigOps Docker Smoke" -e LOG_LEVEL=DEBUG \
  -e DEBUG_MODE=true -e FEATURE_FLAG=true -e DB_HOST=dev-db \
  -e DB_PASSWORD=demo-only -e API_KEY=demo-only \
  config-app:1.0

curl -sSf http://127.0.0.1:5000/health
curl -sSf http://127.0.0.1:5000/ready
curl -sSf http://127.0.0.1:5000/api/config
docker rm -f configops-smoke
```

Key container properties:
- Base image: `python:3.12-slim`
- Non-root execution: `USER 10001:10001` (`configops`)
- Runtime server: Gunicorn (`2` workers, `--worker-tmp-dir /tmp` compatible with read-only root filesystem)

## 12. Kubernetes Setup

Start Minikube (Docker driver, 2 CPUs, 3072 MB RAM) and load the image:

```bash
make cluster-start
make image-load
# Equivalent:
# minikube start --driver=docker --cpus=2 --memory=3072
# minikube image load config-app:1.0
```

Verify context is `minikube`:

```bash
kubectl config current-context
kubectl --context minikube get nodes
```

## 13. Ansible Deployment

### Ansible and Jinja2 Workflow

```mermaid
flowchart TD
  IN["Target Env + ansible/env/target.yml"] --> VAL["Assert Config Schema and Prod Debug Rule"]
  VAL --> TPL["Render configmap.yml.j2 -> SHA-256 Checksum"]
  TPL --> NS["Apply Target Namespace"]
  NS --> SEC["Check/Apply app-secret via stdin (no_log)"]
  SEC --> DEP["Render deployment.yml.j2 and service.yml.j2"]
  DEP --> APP["kubectl apply ConfigMap, Deployment, Service"]
  APP --> WAIT["Wait for Deployment Rollout"]
```

### Bootstrap Credentials and Deploy All Environments

Generate separate random credentials in your shell (never printed or committed):

```bash
source scripts/credentials.sh dev
source scripts/credentials.sh test
source scripts/credentials.sh prod
```

Deploy each environment:

```bash
.venv/bin/ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=dev
.venv/bin/ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=test
.venv/bin/ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=prod
```

Unset exported credentials once deployed (subsequent deploys preserve the cluster Secret automatically unless rotating):

```bash
unset CONFIGOPS_DEV_DB_PASSWORD CONFIGOPS_DEV_API_KEY CONFIGOPS_TEST_DB_PASSWORD CONFIGOPS_TEST_API_KEY CONFIGOPS_PROD_DB_PASSWORD CONFIGOPS_PROD_API_KEY
```

Inspect cluster state:

```bash
make status
make compare
```

## 14. Environment Configuration

| Setting | `dev` ([dev.yml](ansible/env/dev.yml)) | `test` ([test.yml](ansible/env/test.yml)) | `prod` ([prod.yml](ansible/env/prod.yml)) |
|---|---|---|---|
| `app_env` / Namespace | `dev` | `test` | `prod` |
| `app_name` | `ConfigOps Development` | `ConfigOps Testing` | `ConfigOps Production` |
| `app_version` | `'1.0'` | `'1.0'` | `'1.0'` |
| `debug_mode` | `'true'` | `'true'` | `'false'` (enforced) |
| `log_level` | `DEBUG` | `INFO` | `WARNING` |
| `feature_flag` | `'true'` | `'true'` | `'false'` |
| `db_host` | `dev-db` | `test-db` | `prod-db` |
| `replicas` | `1` | `2` | `3` |

> **Declared targets vs. live runtime configuration:** `ansible/env/*.yml` (and Section `03 / ENVIRONMENT MATRIX` in the dashboard) show the **declared baseline targets** in Git, whereas Sections `01 / CONFIGMAP` and `02 / SECRET` and `/api/config`, `/health`, `/ready` always report the **actual live configuration** injected into the responding pod at startup.

## 15. ConfigMap and Secret Explanations

```mermaid
flowchart LR
  CM["ConfigMap: app-config (Public Vars)"] -->|envFrom| POD["Pod Container (config-app:1.0)"]
  SEC["Secret: app-secret (DB_PASSWORD, API_KEY)"] -->|envFrom| POD
  META["Downward API (POD_NAME, POD_NAMESPACE)"] -->|env| POD
  POD --> API["/api/config -> Public values + Secret booleans only"]
```

- **ConfigMap (`app-config`)**: Holds non-sensitive settings (`APP_NAME`, `APP_ENV`, `APP_VERSION`, `DEBUG_MODE`, `LOG_LEVEL`, `DB_HOST`, `FEATURE_FLAG`). Rendered to `ansible/generated/<env>/configmap.yaml`.
- **Secret (`app-secret`)**: Holds `DB_PASSWORD` and `API_KEY`. Passed via `stdin` to `kubectl apply --server-side --field-manager=configops` with `no_log: true` so credentials are never written to disk or printed in Ansible logs.
- **Automatic Pod Replacement**: Kubernetes `envFrom` variables are snapshotted at container startup. `deployment.yml.j2` embeds `configops/config-checksum` (SHA-256 of ConfigMap) and `configops/secret-revision` (Secret `metadata.resourceVersion`) in `spec.template.metadata.annotations`, triggering a zero-downtime `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) whenever configuration or credentials change.

## 16. Dashboard Access URLs

Start port-forwarding (in 3 separate terminals or via `make port-forward`):

```bash
kubectl --context minikube -n dev port-forward svc/config-service 8081:80
kubectl --context minikube -n test port-forward svc/config-service 8082:80
kubectl --context minikube -n prod port-forward svc/config-service 8083:80
```

| Environment | Dashboard URL | Replicas | Log Level | Debug Mode |
|---|---|---:|---|---|
| Development | http://localhost:8081 | 1 | `DEBUG` | `true` |
| Testing | http://localhost:8082 | 2 | `INFO` | `true` |
| Production | http://localhost:8083 | 3 | `WARNING` | `false` |

### Captured Dashboard Screenshots

| Environment | Screenshot |
|---|---|
| Development (`dev`) | ![Dev Dashboard](docs/screenshots/dev-dashboard.png) |
| Testing (`test`) | ![Test Dashboard](docs/screenshots/test-dashboard.png) |
| Production (`prod`) | ![Prod Dashboard](docs/screenshots/prod-dashboard.png) |
| Mobile Responsive | ![Mobile Dashboard](docs/screenshots/mobile-responsive.png) |

## 17. Configuration Update Demonstration

1. Inspect the Docker image ID (`docker image inspect config-app:1.0 --format '{{.Id}}'`).
2. Edit [ansible/env/prod.yml](ansible/env/prod.yml) (`log_level: WARNING` → `log_level: INFO`).
3. Run `.venv/bin/ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=prod`.
4. Observe that `prod` ConfigMap updated, `prod` pods rolled out with new pod names, `/api/config` returns `LOG_LEVEL: INFO`, the container image ID is **unchanged**, and `dev`/`test` pods remain untouched.

## 18. Secret Rotation

```bash
source scripts/credentials.sh test
.venv/bin/ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=test
unset CONFIGOPS_TEST_DB_PASSWORD CONFIGOPS_TEST_API_KEY
```

This updates `app-secret` in `test`, increments its `resourceVersion`, updates `configops/secret-revision` on the `Deployment` template, and rolls out new `test` pods without logging or displaying any Secret values.

## 19. Rollback

```mermaid
flowchart LR
  C1["Edit and Deploy Config Change"] --> CHECK{"Issue Detected?"}
  CHECK -->|Yes| GIT["git log --oneline -- ansible/env/prod.yml"]
  GIT --> RB["ansible-playbook rollback.yml -e target=prod -e config_revision=SHA"]
  RB --> RES["Restores Historical ConfigMap while Retaining Live Secret"]
```

Find a known-good commit and redeploy historical non-secret values:

```bash
git log --oneline -- ansible/env/prod.yml
.venv/bin/ansible-playbook -i ansible/inventory.ini ansible/rollback.yml -e target=prod -e config_revision=COMMIT_HASH
```

Then align your Git working tree (`git revert` or `git checkout`) with the deployed baseline.

## 20. Testing Procedures and Actual Results

Run automated unit and template tests:

```bash
make test
# Or: bash scripts/ops.sh test
# Runs:
#   python -m unittest discover -s app/tests -v  (10 tests)
#   python -m unittest discover -s tests -v      (7 tests)
```

### Verified Acceptance Test Results

| Case | Scenario | Verified Result |
|---|---|---|
| **T1** | Configuration separation & idempotency | Re-running `deploy.yml -e target=dev` produced `changed=0`. All 6 pods shared `config-app:1.0` (`sha256:c9f645ed...`) while returning distinct `dev`/`test`/`prod` configs. |
| **T2** | Dynamic config update (`prod` `WARNING` → `INFO`) | `prod` ConfigMap updated and rolled out replacement pods (`744d7c5fdd-*`); image ID stayed unchanged; `dev`/`test` untouched. |
| **T3** | Feature flag toggle (`prod` `'false'` → `'true'`) | `prod` pods updated and `/api/config` returned `"FEATURE_FLAG":"true"`. |
| **T4** | Secret rotation (`test`) | `test` `app-secret` `resourceVersion` incremented (`1479` → `1953`), `configops/secret-revision` updated, new pods rolled out without printing credentials. |
| **T5** | Pod recovery (`dev`) | Deleting `config-app-779fcbc847-zxtlc` caused Kubernetes Deployment controller to create replacement `config-app-779fcbc847-dqgwv` (`1/1 Running`). |
| **T6** | Scaling (`test` `2` → `3` → `2`) | `kubectl scale` brought `test` to `3/3`; re-running `deploy.yml -e target=test` restored `2/2` declared replicas. |
| **T7** | Configuration rollback (`prod`) | `ansible/rollback.yml` to baseline commit `3ecafbc56083020e84066b3fa8ff182555f0b2c7` restored `LOG_LEVEL=WARNING` and `FEATURE_FLAG=false` while retaining `app-secret` (`RV: 1535`). |
| **T8** | Invalid configuration rejection | Setting `debug_mode: 'true'` in `prod` failed validation (`exit code 2`, `changed=0`) before touching Kubernetes. |

Full checklist and logs are recorded in [docs/demo-and-testing.md](docs/demo-and-testing.md).

## 21. Troubleshooting

- **`docker-credential-desktop: executable file not found` on Ubuntu**: Native Docker Engine with a leftover `"credsStore": "desktop"` in `~/.docker/config.json`. Back up `~/.docker/config.json`, switch to `docker context use default`, and remove the `"credsStore"` entry if Docker Desktop is not installed.
- **`ImagePullBackOff` in Minikube**: Run `minikube image load config-app:1.0` and ensure `imagePullPolicy: IfNotPresent` is set.
- **Port-forward disconnects after rollout**: Pods are replaced on config/secret updates; restart `kubectl port-forward`.
- **`/ready` returns `503`**: Check that `DB_PASSWORD` and `API_KEY` exist in `app-secret` and `DEBUG_MODE` is `'false'` in `prod`.
- **Ansible `CryptographyDeprecationWarning` (DSA)**: Upstream Python 3.14 cryptography warning; non-blocking.

## 22. GitHub Collaboration

```mermaid
flowchart LR
  M["main (protected baseline)"] --> F1["feature/application-docker (Member 1)"]
  M --> F2["feature/kubernetes-config (Member 2)"]
  M --> F3["feature/ansible-automation (Member 3)"]
  F1 -->|PR + CI + Review| M
  F2 -->|PR + CI + Review| M
  F3 -->|PR + CI + Review| M
```

See [docs/team-git-guide.md](docs/team-git-guide.md) for branching commands, contribution rules, PR checklist, and suggested GitHub Issues.

## 23. Team Responsibilities

| Member | Branch | Ownership |
|---|---|---|
| **Member 1** | `feature/application-docker` | Python WSGI backend, dashboard UI/CSS/JS, Dockerfile, `app/tests/` |
| **Member 2** | `feature/kubernetes-config` | Namespaces, manual manifests (`k8s/`), probes, cluster verification |
| **Member 3** | `feature/ansible-automation` | Ansible playbooks, Jinja2 templates, env YAML, rollback, CI, `tests/` |
| **Shared** | `main` | Integration testing, `scripts/`, `Makefile`, documentation & viva demo |

## 24. Security Considerations

- **Least privilege**: Containers run as non-root (`10001:10001`), drop all Linux capabilities (`drop: [ALL]`), mount root filesystem read-only (`readOnlyRootFilesystem: true`), use `RuntimeDefault` seccomp, and set `automountServiceAccountToken: false`.
- **No secret leakage**: `/api/config` exposes boolean secret presence only; `deploy.yml` applies Secrets via `stdin` with `no_log: true`; HTTP responses include `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and strict CSP.
- **Production guardrails**: Both `app.py` and `deploy.yml` block `DEBUG_MODE=true` when `APP_ENV=prod`.
- **Cluster safety note**: Kubernetes Secrets are base64-encoded by default; real production clusters require etcd encryption at rest, RBAC, and an external secrets manager.

## 25. Project Limitations

- `DB_HOST`, `DB_PASSWORD`, and `API_KEY` are illustrative demonstration configurations; no real database or external API is provisioned.
- `prod` is a simulated namespace inside local Minikube, not a hardened multi-node production cluster.
- The dashboard inspects only the single responding pod (`automountServiceAccountToken: false` prevents cluster-wide Kubernetes API queries by design); cluster-wide pod counts use `kubectl` or `scripts/status.sh`.
- `app_version` (`1.0`) and `config-app:1.0` are coupled across `app/app.py` (default), `ansible/deploy.yml`, and `ansible/templates/deployment.yml.j2` for this lab release.

## 26. Shutdown and Restart Commands

**Stop only ConfigOps port-forwards (keeps Kubernetes pods and unrelated workloads running):**

```bash
bash scripts/ops.sh stop
# Or with make installed: make stop
```

**Explicitly stop the entire Minikube cluster (separate operation; preserves cluster state):**

```bash
bash scripts/ops.sh cluster-stop
# Or: minikube stop
```

**Restart later:**

```bash
bash scripts/ops.sh cluster-start
kubectl --context minikube get pods -A -l app=config-app
bash scripts/ops.sh port-forward
```

**Optional full resource cleanup (destructive to lab namespaces only):**

```bash
for ns in dev test prod; do
  kubectl --context minikube -n "$ns" delete deployment/config-app service/config-service configmap/app-config secret/app-secret --ignore-not-found
done
```

## 27. Viva Questions and Answers

1. **Why does updating a ConfigMap not update environment variables inside already-running pods?**
   Kubernetes injects `envFrom` variables only when a container process starts. To propagate changes, `deploy.yml` writes a SHA-256 checksum of the rendered ConfigMap into the Pod template annotation (`configops/config-checksum`), forcing a rolling replacement.
2. **Why use both ConfigMaps and Secrets instead of putting everything in one ConfigMap?**
   ConfigMaps store non-sensitive public configuration and can be versioned in Git. Secrets store credentials (`DB_PASSWORD`, `API_KEY`), can be restricted via RBAC, and are excluded from Git and Ansible logs (`no_log: true`, `stdin`).
3. **How do you prove the same Docker image is reused across all environments?**
   Inspect `docker image inspect config-app:1.0 --format '{{.Id}}'` and `kubectl get pods -A -l app=config-app -o custom-columns=NS:.metadata.namespace,POD:.metadata.name,IMAGE_ID:.status.containerStatuses[0].imageID`. Every pod across `dev`, `test`, and `prod` reports the identical image ID.
4. **What is the difference between `/health` (liveness) and `/ready` (readiness)?**
   `/health` checks whether the WSGI server process is alive (`200 OK`). `/ready` checks whether configuration is valid and required Secrets are present (`200 OK` or `503`), preventing Kubernetes Services from routing traffic to misconfigured pods.
5. **Why is `kubectl rollout undo` insufficient for ConfigMap rollbacks?**
   `kubectl rollout undo` restores the previous Deployment ReplicaSet spec, which still points to the same mutable `app-config` ConfigMap name. `ansible/rollback.yml` solves this by checking out historical `ansible/env/<target>.yml` from Git, re-rendering the ConfigMap with a new checksum, and keeping the live Secret intact.
