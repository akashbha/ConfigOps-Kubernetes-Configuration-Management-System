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
