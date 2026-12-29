# Acceptance tests and viva demonstration (ConfigShop)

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
  P --> U[ConfigShop storefront + Ops panel]
```

## Five-minute viva demo script

1. **Show 3 environments side-by-side** (`8081` dev, `8082` test, `8083` prod):
   - Same Docker image (`config-app:1.0`), visibly different behavior:
     - `dev`: 50% off (₹1,000 headphones), beta Smart Watch visible, recommendations ON, `mock` payment, `[DEBUG]` logs, detailed JSON errors.
     - `test`: 20% off (₹1,600 headphones), QA Wireless Mouse visible, recommendations ON, `sandbox` payment, `[INFO]` logs, controlled errors with `REF-XXXXXX`.
     - `prod`: 10% off (₹1,800 headphones), only 4 approved items, recommendations OFF, `live-sim` payment, `[WARNING]` logs, clean user-friendly errors.
2. **Dynamic discount update (Diwali sale) without rebuilding image**:
   - Change `discount_percentage: '10'` → `'30'` in `ansible/env/prod.yml`.
   - Run `make deploy-prod`.
   - Refresh `http://localhost:8083`: Wireless Headphones drop from ₹1,800 → ₹1,400 while the container image ID stays identical.
3. **Maintenance mode demo**:
   - Set `maintenance_mode: 'true'` in `ansible/env/prod.yml` and run `make deploy-prod`.
   - Refresh `prod`: maintenance banner appears, `/ready` stays `200 OK` (so Kubernetes keeps serving the page), and clicking checkout returns `HTTP 503` with a friendly message.
4. **Invalid configuration rejection**:
   - Set `discount_percentage: '150'` (or `debug_mode: 'true'`) in `ansible/env/prod.yml`.
   - Run `make deploy-prod` → Ansible fails validation (`changed=0`) before touching Kubernetes.
5. **Pod self-healing (fault tolerance)**:
   - Run `kubectl --context minikube -n prod delete pod <POD_NAME>`.
   - Watch replacement spin up (`kubectl --context minikube -n prod get pods -w`) while the other 2 `prod` pods keep ConfigShop online.
6. **Defective image rollback (`v2` → `v1`)**:
   - Build/load a versioned tag (e.g., `config-app:2.0-bad`) into Minikube and deploy to `test`:
     `ansible-playbook -i ansible/inventory.ini ansible/deploy.yml -e target=test -e image_tag=2.0-bad`
   - Roll back with `make rollback-image ENV=test` (or `make rollback-image ENV=test IMAGE_TAG=1.0`).
   - Show that `config-app:1.0` is restored and `kubectl rollout history deployment/config-app -n test` records the revision.

## Acceptance test checklist

| ID | Test | Expected result |
|---|---|---|
| T01 | Build Docker image & smoke test `/health`, `/ready`, `/api/catalog`, `/api/checkout` | All respond; checkout computes discounted total server-side |
| T02 | Deploy `dev`, `test`, `prod` via Ansible | 1 + 2 + 3 = 6 ready pods sharing identical `config-app:1.0` image ID |
| T03 | Compare 3 environments in browser | Distinct catalog items, discounts (50/20/10%), payment modes, recommendation visibility, log levels, error formats |
| T04 | Update `prod` `discount_percentage` `10` → `30` | New `prod` pods roll out; headphones ₹1,800 → ₹1,400; image ID unchanged; `dev`/`test` untouched |
| T05 | Toggle `prod` `feature_recommendation` `false` → `true` | Recommended shelf appears and `/api/catalog` returns recommendations |
| T06 | Enable `maintenance_mode: 'true'` | Banner visible, `/ready` stays `200`, `POST /api/checkout` returns `503` |
| T07 | Rotate `test` Secret via `scripts/credentials.sh test` | `app-secret` `resourceVersion` bumps, pods roll, zero secret values printed |
| T08 | Set invalid `discount_percentage: '150'` or `prod` `debug_mode: 'true'` | Ansible exits non-zero before mutating cluster |
| T09 | Delete one `prod` pod | Replacement created automatically while 2 remaining pods serve requests |
| T10 | Roll back config via `ansible/rollback.yml` | Historical ConfigMap restored while retaining live Secret |
| T11 | Deploy bad image tag to `test` and run `ansible/rollback_image.yml` | Stable `config-app:1.0` restored cleanly |
| T12 | Check GitHub Actions on PR/branch | Unit tests, manifest tests, Ansible syntax/render checks, Docker smoke test all pass |

## Verification status on branch `anmol`

- **Verified locally (Windows, Python 3.13.5, Node)**:
  - `python -m unittest discover -s app/tests -v` — **11/11 passed** (discounts, catalog gating, server-side checkout pricing, error detail modes, maintenance mode, log filtering, secret non-leakage, validation, asset security headers).
  - `python -m unittest discover -s tests -v` — **9/9 passed** (Jinja2 rendering for `dev`/`test`/`prod`, checksum trigger on discount change, image tag override, manual demo checksum match, YAML parsing).
  - `python scripts/compare.py` — confirmed aligned diff across all 13 settings.
  - `node --check app/static/app.js` — passed.
- **Not run on this Windows host (no Docker/kubectl/Minikube/Ansible installed locally)**:
  - Ansible `--syntax-check` / offline render, Docker build smoke test, and live Minikube cluster deployment. Run those via GitHub Actions CI on push to `anmol` or on a Linux/WSL2 machine with Docker + Minikube.
