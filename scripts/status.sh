#!/usr/bin/env bash
set -euo pipefail
context="${1:-minikube}"
for ns in dev test prod; do
  printf '\n=== %s ===\n' "$ns"
  kubectl --context "$context" -n "$ns" get deployment,pods,services -l app=config-app
  kubectl --context "$context" -n "$ns" get configmap app-config -o yaml
  kubectl --context "$context" -n "$ns" get secret app-secret -o custom-columns=NAME:.metadata.name,TYPE:.type
 done
