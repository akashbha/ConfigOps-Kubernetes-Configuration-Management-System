# Three-member collaboration guide

## Responsibilities and integration

- Member 1: ConfigShop e-commerce app API, UI, product catalog, Docker image, and application tests. Branch `feature/application-docker` (ConfigShop upgrade currently developed on `anmol`).
- Member 2: manual Kubernetes resources, probes, self-healing tests, and live cluster checks. Branch `feature/kubernetes-config`.
- Member 3: Ansible deployment, Jinja2 template rendering, config & image rollback, CI, and manifest tests. Branch `feature/ansible-automation`.

All members must agree on container port 5000, service port 80, `app-config`, `app-secret`, namespaces `dev`/`test`/`prod`, default image `config-app:1.0` (with optional `image_tag` overrides), and routes `/`, `/api/config`, `/api/catalog`, `/api/checkout`, `/health`, `/ready`. The Ansible environment files (`ansible/env/{dev,test,prod}.yml`) are the authoritative desired configuration; `k8s/manual-demo/` manifests are isolated dev-only examples.

## Repository setup (`main`)

The project is hosted at `https://github.com/akashbha/ConfigOps-Kubernetes-Configuration-Management-System.git` with `main` as the default integration branch.

1. Repository coordinator invites teammates via **Settings → Collaborators** on GitHub and enables branch protection / required CI checks on `main` if available.
2. Every teammate clones the repository:

```bash
git clone https://github.com/akashbha/ConfigOps-Kubernetes-Configuration-Management-System.git
cd ConfigOps-Kubernetes-Configuration-Management-System
git config user.name "Your Name"
git config user.email "Your GitHub email"
```

3. Choose your assigned branch (one per member):

```bash
git switch -c feature/application-docker
# OR: git switch -c feature/kubernetes-config
# OR: git switch -c feature/ansible-automation
# (Personal integration branch: anmol)
git push -u origin HEAD
```

4. Daily workflow while on your feature branch:

```bash
git fetch origin
git merge origin/main
# edit, run tests, review git diff
git status
git add <your-changed-files>
git commit -m "Describe your actual tested change"
git push
```

Replace the placeholder path with specific changed files. Do not stage credentials. Open a PR to `main`, request another teammate's review, resolve CI failures/conflicts, then merge. Update your local `main` after merge.

## Contribution guidelines

- Keep changes scoped to your assigned module and feature branch.
- Run `make test` and `make check` (or `bash scripts/ops.sh test` / `check`) before opening a pull request.
- Never commit `.env`, `ansible/generated/`, `ansible/vault-password.txt`, private keys, kubeconfigs, or actual credentials.
- Never hardcode environment-specific values (`dev`, `test`, `prod` discounts, hosts, payment providers, or flags) inside `app/app.py` or `app/Dockerfile`.
- Update documentation (`README.md` or `docs/`) whenever commands, environment variables, or architecture contracts change.

## Pull request checklist

1. Rebase or merge latest `origin/main` into your feature branch.
2. Confirm all unit tests (`app/tests/` — 11 tests, `tests/` — 9 tests) and Ansible syntax/offline checks pass.
3. Verify `git diff` contains no secrets, temporary files, or unrelated edits.
4. Include a short summary of what was tested (local preview, Docker hardened smoke test, or Minikube rollout).
5. Request review from at least one other team member and wait for the `ConfigOps validation` CI workflow to pass before merging.

## Suggested GitHub Issues for the 3-member team

| Issue | Assignee | Branch | Acceptance criteria |
|---|---|---|---|
| `#1` ConfigShop storefront, pricing, flags & checkout | Member 1 | `feature/application-docker` / `anmol` | Dynamic discounts, catalog gating, recommendation flag, maintenance mode, env-aware errors, and 11 app unit tests pass |
| `#2` Validate Kubernetes manual manifests, probes & self-healing | Member 2 | `feature/kubernetes-config` | Manual `dev` demo matches ConfigMap checksum, runs non-root read-only, passes probes, and recovers from pod deletion |
| `#3` Automate multi-env ConfigMap/Secret rollout & image/config rollback | Member 3 | `feature/ansible-automation` | `deploy.yml`, `rollback.yml`, and `rollback_image.yml` validate inputs (`0`–`90` discount, prod guardrails) and trigger clean rollouts |
| `#4` Verify end-to-end acceptance suite on Minikube | Shared | `main` | All 12 acceptance checks in `docs/demo-and-testing.md` pass across `dev`, `test`, and `prod` (6 ready pods) |
