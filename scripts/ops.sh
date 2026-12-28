#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON=".venv/bin/python"
[[ -x "$PYTHON" ]] || PYTHON="python3"
ANSIBLE_PLAYBOOK=".venv/bin/ansible-playbook"
[[ -x "$ANSIBLE_PLAYBOOK" ]] || ANSIBLE_PLAYBOOK="ansible-playbook"
KUBE_CONTEXT="${KUBE_CONTEXT:-minikube}"
IMAGE="${IMAGE:-config-app:1.0}"

case "${1:-help}" in
  check)
    for cmd in git python3 docker kubectl minikube; do
      command -v "$cmd" >/dev/null || { echo "Missing required command: $cmd" >&2; exit 1; }
    done
    command -v "$ANSIBLE_PLAYBOOK" >/dev/null || [[ -x "$ANSIBLE_PLAYBOOK" ]] || { echo "Missing ansible-playbook" >&2; exit 1; }
    git --version
    python3 --version
    docker --version
    kubectl version --client --output=yaml | grep gitVersion
    minikube version | head -n1
    "$ANSIBLE_PLAYBOOK" --version | head -n1
    "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/deploy.yml --syntax-check
    "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/rollback.yml --syntax-check
    "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/rollback_image.yml --syntax-check
    ;;
  build) docker build -t "$IMAGE" ./app ;;
  test)
    "$PYTHON" -m unittest discover -s app/tests -v
    "$PYTHON" -m unittest discover -s tests -v
    ;;
  render-all)
    for env in dev test prod; do
      "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/deploy.yml -e "target=$env render_only=true"
    done
    ;;
  cluster-start)
    minikube start --driver=docker --cpus=2 --memory=3072
    kubectl config use-context "$KUBE_CONTEXT" >/dev/null
    kubectl --context "$KUBE_CONTEXT" get nodes
    ;;
  cluster-stop)
    minikube stop
    ;;
  image-load)
    minikube image load "$IMAGE"
    ;;
  deploy-dev) "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/deploy.yml -e "target=dev kube_context=$KUBE_CONTEXT" ;;
  deploy-test) "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/deploy.yml -e "target=test kube_context=$KUBE_CONTEXT" ;;
  deploy-prod) "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/deploy.yml -e "target=prod kube_context=$KUBE_CONTEXT" ;;
  deploy-all)
    for env in dev test prod; do
      "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/deploy.yml -e "target=$env kube_context=$KUBE_CONTEXT"
    done
    ;;
  rollback-image)
    target="${2:-test}"
    tag="${3:-}"
    if [[ -n "$tag" ]]; then
      "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/rollback_image.yml -e "target=$target image_tag=$tag kube_context=$KUBE_CONTEXT"
    else
      "$ANSIBLE_PLAYBOOK" -i ansible/inventory.ini ansible/rollback_image.yml -e "target=$target kube_context=$KUBE_CONTEXT"
    fi
    ;;
  status)
    bash scripts/status.sh "$KUBE_CONTEXT"
    kubectl --context "$KUBE_CONTEXT" get pods -A -l app=config-app -o wide
    ;;
  compare) "$PYTHON" scripts/compare.py ;;
  port-forward)
    pkill -f "kubectl --context $KUBE_CONTEXT -n (dev|test|prod) port-forward svc/config-service" 2>/dev/null || true
    kubectl --context "$KUBE_CONTEXT" -n dev port-forward svc/config-service 8081:80 >/tmp/configops-pf-dev.log 2>&1 &
    kubectl --context "$KUBE_CONTEXT" -n test port-forward svc/config-service 8082:80 >/tmp/configops-pf-test.log 2>&1 &
    kubectl --context "$KUBE_CONTEXT" -n prod port-forward svc/config-service 8083:80 >/tmp/configops-pf-prod.log 2>&1 &
    sleep 2
    echo "Dashboards: http://localhost:8081 (dev) | http://localhost:8082 (test) | http://localhost:8083 (prod)"
    ;;
  stop)
    pkill -f "kubectl --context $KUBE_CONTEXT -n (dev|test|prod) port-forward svc/config-service" 2>/dev/null || true
    echo "Stopped ConfigOps port-forwarding processes (cluster workloads unchanged)."
    ;;
  *)
    echo "Usage: bash scripts/ops.sh {check|build|test|render-all|cluster-start|cluster-stop|image-load|deploy-dev|deploy-test|deploy-prod|deploy-all|rollback-image|status|compare|port-forward|stop}"
    ;;
esac
