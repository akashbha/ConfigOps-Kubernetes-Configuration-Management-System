# ConfigOps — Kubernetes Configuration Management System

**Project 18 | DevOps | 3-member team**

Build once, configure externally, deploy to three environments. A single Docker image runs in `dev`, `test` and `prod`. Ansible renders reusable Jinja2 templates; Kubernetes provides public configuration through ConfigMaps and sensitive settings through Secrets. A responsive dashboard shows the responding pod's actual configuration and credential presence, never credential values.

## Quick start: preview without Docker or Kubernetes

Clone the repository, open a terminal in the project root, and run:

```bash
git clone https://github.com/akashbha/ConfigOps-Kubernetes-Configuration-Management-System.git
cd ConfigOps-Kubernetes-Configuration-Management-System
APP_ENV=dev APP_NAME='ConfigOps Development' LOG_LEVEL=DEBUG DEBUG_MODE=true FEATURE_FLAG=true DB_HOST=dev-db DB_PASSWORD=demo-only API_KEY=demo-only python3 app/app.py
```

Open http://localhost:5000. Ctrl+C stops the server. These sample values are fake. The local preview uses Python's standard-library WSGI server; Docker uses Gunicorn. The three environment links require separate Kubernetes port-forwards, described below. This is not a cluster-wide admin interface.

## Prerequisites for full deployment

Ubuntu or WSL2 Bash, Python 3.12 recommended, Git, Docker (running), kubectl and Minikube. Allow roughly 2 CPUs and 4 GB RAM for Minikube, more if your machine permits. Verify these commands before proceeding:

```bash
git --version
python3 --version
docker info
kubectl version --client
minikube version
```

Install Ansible in a virtual environment (Ubuntu may need `sudo apt install python3-venv`):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r ansible/requirements.txt
ansible-playbook --version
```

Official install guides: [Docker](https://docs.docker.com/engine/install/), [kubectl](https://kubernetes.io/docs/tasks/tools/), [Minikube](https://minikube.sigs.k8s.io/docs/start/), [Ansible](https://docs.ansible.com/ansible/latest/installation_guide/intro_installation.html).

## Full deployment (from repository root)

### 1. Build one image and load it into the local cluster

```bash
docker build -t config-app:1.0 ./app
minikube start --driver=docker --cpus=2 --memory=4096
minikube image load config-app:1.0
kubectl --context minikube get nodes
```

The playbook explicitly targets context `minikube` by default. Do not point it at a real production cluster. `prod` is a simulated production namespace. If the app source changes, build a new version/tag and update the declared image/version consistently; the configuration-only demo never rebuilds the image.

### 2. Generate credentials for the lab (do once for bootstrap)

```bash
source scripts/credentials.sh dev
source scripts/credentials.sh test
source scripts/credentials.sh prod
```

These commands generate different random placeholder credentials and export them into the current Bash shell without printing them. Add `prompt` after an environment to enter your own values privately. Do not use shell tracing (`set -x`) or put real credentials in Git. The credentials do not connect to an external database/API in this project.

### 3. Deploy through Ansible

```bash
ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=dev
ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=test
ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=prod
```

The playbook validates the configuration, renders the ConfigMap, creates the namespace and Secret, renders Deployment and Service, applies resources, and waits for rollout. Non-secret manifests appear under `ansible/generated/<environment>/`; Secret data is passed over stdin and hidden in Ansible output. The ConfigMap checksum and Secret resource version are placed in pod-template annotations to trigger rolling replacement on changes. Kubernetes environment variables are snapshots at container startup; changes do not update existing processes automatically.

Once bootstrap succeeds, unset the exported values. Future deploys retain the existing Secret unless both credentials for that environment are provided again:

```bash
unset CONFIGOPS_DEV_DB_PASSWORD CONFIGOPS_DEV_API_KEY CONFIGOPS_TEST_DB_PASSWORD CONFIGOPS_TEST_API_KEY CONFIGOPS_PROD_DB_PASSWORD CONFIGOPS_PROD_API_KEY
```

### 4. View all three dashboards

Run these in **three separate terminals**, and keep the commands running:

```bash
kubectl --context minikube -n dev port-forward svc/config-service 8081:80
```
```bash
kubectl --context minikube -n test port-forward svc/config-service 8082:80
```
```bash
kubectl --context minikube -n prod port-forward svc/config-service 8083:80
```

| Environment | URL | Desired replicas | Debug | Log level |
|---|---|---:|---|---|
| dev | http://localhost:8081 | 1 | true | DEBUG |
| test | http://localhost:8082 | 2 | true | INFO |
| prod | http://localhost:8083 | 3 | false | WARNING |

`/api/config` returns allowlisted runtime data, `/health` reports process liveness, `/ready` checks required settings and credential presence. No real DB connectivity is tested. Port-forward may stop when its selected pod is replaced: restart it after a rollout if necessary.

### 5. Inspect actual cluster state

```bash
bash scripts/status.sh
python scripts/compare.py
kubectl --context minikube get pods -A -l app=config-app
```

Expected result: six application pods across the three namespaces, assuming the default configurations and successful scheduling. `compare.py` reads desired Git-tracked YAML; it does not report live cluster state.

## Main demo: configuration change without rebuilding Docker

1. Record `docker image inspect config-app:1.0 --format '{{.Id}}'` and the current prod pods.
2. Edit `ansible/env/prod.yml`: change `log_level: WARNING` to `log_level: INFO`. Leave `debug_mode: 'false'`.
3. Run `ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=prod`.
4. Confirm that the prod pods were replaced, the same image ID is still present, and the refreshed prod dashboard now reports INFO. Dev and test are unchanged. Compare image IDs and screenshot evidence for the report.

## Rotation, rollback and validation

**Secret rotation:** source `scripts/credentials.sh test` again, deploy test, then unset `CONFIGOPS_TEST_DB_PASSWORD CONFIGOPS_TEST_API_KEY`. This rotates the lab Secret and changes the pod-template annotation. Never rotate production credentials without coordinating the real service (not applicable to this demo).

**Rollback:** requires a Git repository and a previous commit with the desired environment YAML. Use `git log --oneline -- ansible/env/prod.yml`, choose a known-good commit hash and run:

```bash
ansible-playbook -i ansible/inventory.ini ansible/rollback.yml -e target=prod -e config_revision=COMMIT_HASH
```

Replace `COMMIT_HASH` with a 7–40-character Git SHA. The playbook re-renders the historical non-secret values using the current templates; existing Secrets are retained. This does not rewind the Git working tree or roll back application binaries. Follow up with a reviewed Git revert or equivalent config edit to keep the repository aligned with deployed desired state. `kubectl rollout undo` alone is not a reliable ConfigMap rollback because the referenced ConfigMap remains mutable.

**Offline rendering:** no Kubernetes cluster or credentials needed:

```bash
ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=dev -e render_only=true
```

Do not manually apply render-only deployment YAML: it has a placeholder Secret revision. Use the deploy playbook for actual deployment.

**Tests:**

```bash
python -m unittest discover -s app/tests -v
python -m unittest discover -s tests -v
ansible-playbook -i ansible/inventory.ini ansible/deploy.yml --syntax-check
```

GitHub Actions runs the Python tests, Ansible syntax checks, offline rendering for all environments, and a Docker smoke test automatically on every push and pull request. Live cluster acceptance tests are in [docs/demo-and-testing.md](docs/demo-and-testing.md).

## Repository structure and ownership

| Folder | Owner | Responsibility |
|---|---|---|
| `app/` | Member 1 | Python backend, dashboard, Docker and app tests |
| `k8s/` | Member 2 | Namespaces, manual manifests, health checks and cluster verification |
| `ansible/`, `.github/`, `tests/` | Member 3 | Variables, templates, deployment, rollback and automation tests |
| `scripts/`, `docs/` | Shared | Verification, setup and project evidence |

See [docs/team-git-guide.md](docs/team-git-guide.md) for branching, pull request, and collaboration instructions; each teammate should review, test, and iterate on their assigned module via feature branches.

## Security and scope

- Secrets are base64 encoded by Kubernetes, not encrypted merely by being Secrets. Real systems require encryption at rest, RBAC and credential lifecycle controls.
- The app does not use a Kubernetes API token. It is intentionally a read-only internal lab dashboard, not an authenticated management console.
- `DB_HOST` and credentials are illustrative. No database or external API is deployed. Production is a simulated namespace, not a hardened production system.
- This version uses Python WSGI rather than Flask to allow a dependency-free local preview and executable tests. Gunicorn is installed inside the Docker image.
- Unit tests, manifest contract tests, and Ansible syntax/offline rendering checks pass locally; full live deployment requires Docker, kubectl, and a running Minikube cluster.

## Cleanup

Stop port forwards with Ctrl+C. To remove only this project's named resources from your disposable lab namespaces:

```bash
for ns in dev test prod; do
  kubectl --context minikube -n "$ns" delete deployment/config-app service/config-service configmap/app-config secret/app-secret --ignore-not-found
done
minikube stop
```

This removes the project's running apps and Secrets. Do not run against real workloads. Namespace deletion is deliberately not automated.
