# Acceptance tests and viva demonstration

## System flow

```mermaid
flowchart TD
  G[Git repository] --> B[Docker build: config-app:1.0]
  G --> V[dev.yml / test.yml / prod.yml]
  V --> A[Ansible validates and renders Jinja2]
  S[Runtime credentials] --> A
  A --> C[ConfigMap and Secret per namespace]
  A --> D[Deployment and Service per namespace]
  B --> D
  C --> D
  D --> P[1 dev pod / 2 test pods / 3 prod pods]
  P --> U[Dashboard via port-forward]
```

## Manual acceptance test checklist (execute on your cluster)

| ID | Test | Expected result |
|---|---|---|
| T01 | Build Docker and run with sample environment variables | Dashboard and /health respond |
| T02 | Deploy dev/test/prod using Ansible | All three deployments reach available status |
| T03 | Inspect all application pods | 1 + 2 + 3 = 6 ready pods |
| T04 | Open all three service port-forwards | Different environment settings; same image tag |
| T05 | Inspect `/api/config` | Only secret presence booleans; no values |
| T06 | Change prod log level WARNING → INFO; deploy prod | New prod pods; new log level; unchanged image; other environments unchanged |
| T07 | Deploy same config again without supplying credentials | No intended pod-template change; no unnecessary rollout |
| T08 | Rotate test lab credentials | Test Secret revision and pod template change; no values printed |
| T09 | Change prod debug_mode to 'true', run playbook | Validation fails before cluster mutation; revert file |
| T10 | Delete one dev pod by its actual name | Deployment creates a replacement; restart port-forward if needed |
| T11 | Roll back to prior committed prod configuration | Previous non-secret settings restored; Secret retained |
| T12 | Open GitHub Actions after a push/PR | All configured checks pass |

### Useful commands

```bash
kubectl --context minikube -n prod get pods -l app=config-app -o wide
kubectl --context minikube -n prod rollout history deployment/config-app
kubectl --context minikube -n dev logs deployment/config-app --tail=20
kubectl --context minikube -n dev describe deployment config-app
kubectl --context minikube -n dev get events --sort-by=.lastTimestamp
```

Do not dump `kubectl get secret -o yaml` or `kubectl exec ... env` in the demo. These can reveal credentials.

## Evidence to capture

1. Architecture diagram above and team Git branches/PRs.
2. Docker image build and `docker images config-app`.
3. Ansible successful recap for each environment.
4. Six application pods and deployment readiness.
5. Three browser dashboards (credentials masked/presence only).
6. Before/after configuration and unchanged image ID, pod replacement.
7. GitHub Actions results and rollback test.

No fabricated screenshots or results. Record actual outcomes and any errors encountered.

### Verified execution log (local Minikube run)

- **Docker image**: `config-app:1.0` (`sha256:8e3166b53c00fe5a107dfa2ad97092de4d1fdd27fcdef15e2cacf6b7f69e70a7`, non-root user `10001:10001`).
- **Baseline cluster state**: 3 namespaces (`dev`, `test`, `prod`), 3 ConfigMaps (`app-config`), 3 Secrets (`app-secret`), 3 Deployments (`config-app`), 3 Services (`config-service`), and 6 ready pods (`1` dev + `2` test + `3` prod), all running container image ID `sha256:c9f645ed29a27e27ebc6ba507af52b1d680e95660a38dec78ee71bfe3c92fb6a`.
- **T02 / T03 / T04**: Verified `/api/config`, `/health`, `/ready`, `/` and `/favicon.ico` return HTTP 200 across `http://localhost:8081` (`dev`), `http://localhost:8082` (`test`), and `http://localhost:8083` (`prod`), with `secrets` showing boolean presence only.
- **T06 / T07 (idempotency & prod log update)**: Re-running `deploy.yml -e target=dev` without credentials yielded `changed=0`. Updating `prod` `log_level` from `WARNING` to `INFO` rolled out new `prod` pods while preserving the Docker image ID and leaving `dev`/`test` untouched.
- **T08 (`test` Secret rotation)**: Re-sourcing `scripts/credentials.sh test` and redeploying rotated `app-secret` (`resourceVersion` `1479` → `1953`) and triggered a rolling replacement without printing Secret values.
- **T10 (pod recovery) & scaling**: Deleting `dev` pod `config-app-779fcbc847-zxtlc` triggered automatic replacement (`config-app-779fcbc847-dqgwv`); scaling `test` to 3 replicas and re-running Ansible restored 2 replicas.
- **T11 (Git rollback) & T09 (invalid config)**: Rolling `prod` back via `ansible/rollback.yml` to commit `3ecafbc56083020e84066b3fa8ff182555f0b2c7` restored `LOG_LEVEL=WARNING` and `FEATURE_FLAG=false` while keeping `app-secret` (`resourceVersion: 1535`). Setting `debug_mode: 'true'` in `prod` failed validation (`exit code 2`, `changed=0`) before touching Kubernetes.
- **Screenshots**: Captured from the live port-forwarded dashboards in [docs/screenshots/](screenshots/).

## Viva division

Member 1 explains external configuration, WSGI endpoints, Docker image reuse, UI and app tests. Member 2 explains namespaces, Pods, Deployments, Services, ConfigMaps, Secrets, probes and recovery. Member 3 explains Ansible, Jinja2, validation, checksums, Secret revision, CI, and Git rollback. All should explain why changing environment variables requires pod replacement.

## Troubleshooting

- Docker not running: start the Docker daemon/Desktop and verify `docker info`.
- Minikube unreachable: check `minikube status`, `kubectl --context minikube get nodes` and `minikube logs`; do not delete a cluster containing needed work.
- ImagePullBackOff: verify the local image name and run `minikube image load config-app:1.0`.
- CreateContainerConfigError: check the named ConfigMap and Secret exist in the same namespace (do not print Secret contents).
- Pending pods: inspect pod events and node resources; increase Minikube memory/CPU or stop unrelated workloads.
- Readiness failure: verify public settings and that both Secret keys exist; use the playbook to supply credentials.
- Port-forward stops after rollout: rerun the relevant port-forward command.
- Ansible not found: activate `.venv`, install `ansible/requirements.txt`, verify `ansible-playbook --version`.
- Conflict applying a Secret after manual demo: use a fresh disposable namespace or remove only the manual demo resources first; do not force ownership conflicts on real workloads.
