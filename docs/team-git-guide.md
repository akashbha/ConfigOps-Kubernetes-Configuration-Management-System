# Three-member collaboration guide

## Responsibilities and integration

- Member 1: app API, UI, Docker and application tests. Branch `feature/application-docker`.
- Member 2: manual Kubernetes resources, probes and live cluster checks. Branch `feature/kubernetes-config`.
- Member 3: Ansible deployment, template rendering, configuration rollback, CI and manifest tests. Branch `feature/ansible-automation`.

All members must agree on image `config-app:1.0`, container port 5000, service port 80, `app-config`, `app-secret`, namespaces dev/test/prod and routes `/api/config`, `/health`, `/ready`. The Ansible environment files are the authoritative desired configuration; manual demo manifests are isolated examples.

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

Replace the placeholder path with specific changed files. Do not stage credentials. Open a PR to main, request another teammate's review, resolve CI failures/conflicts, then merge. Update your local main after merge. New work can use new feature branches. Never create artificial commits to misrepresent contributions; the supplied starter is complete, and members should test, understand, and improve their modules themselves.

## Suggested work sequence

Day 1: coordinator initializes repo; all install tools and read the contract. Day 2: Member 1 runs local preview and Docker, Member 2 verifies manual dev demo on their own cluster, Member 3 runs Ansible offline rendering and CI. Day 3: each opens a PR with real fixes, improvements and evidence. Day 4: merge and run the complete deployment on one shared demonstration machine. Day 5: test updates, rotation, rollback, pod recovery and prepare the report.

Git synchronizes files, not running Minikube clusters, shell exports, or Docker images. Each member can build and run independently. Use one team's machine for the final integrated demo. Do not send Secret values in group chats or screenshot them.

## Contribution guidelines

- Keep changes scoped to your assigned module and feature branch.
- Run `make test` and `make check` before opening a pull request.
- Never commit `.env`, `ansible/generated/`, `ansible/vault-password.txt`, private keys, kubeconfigs, or actual credentials.
- Never hardcode environment-specific values (`dev`, `test`, `prod` URLs/hosts/flags) inside `app/app.py` or `app/Dockerfile`.
- Update documentation (`README.md` or `docs/`) whenever commands, environment variables, or architecture contracts change.

## Pull request checklist

1. Rebase or merge latest `origin/main` into your feature branch.
2. Confirm all unit tests (`app/tests/` and `tests/`) and Ansible syntax/offline checks pass.
3. Verify `git diff` contains no secrets, temporary files, or unrelated edits.
4. Include a short summary of what was tested (local preview, Docker smoke test, or Minikube rollout).
5. Request review from at least one other team member and wait for the `ConfigOps validation` CI workflow to pass before merging.

## Suggested GitHub Issues for the 3-member team

| Issue | Assignee | Branch | Acceptance criteria |
|---|---|---|---|
| `#1` Enhance dashboard & readiness checks | Member 1 | `feature/application-docker` | `/health`, `/ready`, `/favicon.ico`, and environment matrix work cleanly; 10 unit tests pass |
| `#2` Validate Kubernetes manual manifests & probes | Member 2 | `feature/kubernetes-config` | Manual `dev` demo deploys cleanly with non-root security context and passes probe checks |
| `#3` Automate multi-env ConfigMap/Secret rollout & rollback | Member 3 | `feature/ansible-automation` | `deploy.yml` and `rollback.yml` trigger rolling updates on checksum/Secret RV changes without exposing secrets |
| `#4` Verify end-to-end 8-case acceptance suite on Minikube | Shared | `main` | All 8 config/recovery test cases pass with 6 ready pods across `dev`, `test`, `prod` |
