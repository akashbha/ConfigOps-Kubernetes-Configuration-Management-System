#!/usr/bin/env bash
# Source in Bash, not execute: source scripts/credentials.sh dev
# Generates random lab credentials or accepts hidden manual input.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  echo 'Use: source scripts/credentials.sh dev|test|prod [prompt]' >&2
  exit 1
fi
_configops_credentials() {
  local env="${1:-}" mode="${2:-random}" prefix db api
  case "$env" in dev|test|prod) ;; *) echo 'Choose dev, test, or prod.' >&2; return 1;; esac
  prefix="CONFIGOPS_${env^^}"
  if [[ "$mode" == prompt ]]; then
    read -rsp "Database password ($env): " db; echo
    read -rsp "API key ($env): " api; echo
    [[ -n "$db" && -n "$api" ]] || { echo 'Both values are required.' >&2; return 1; }
  elif [[ "$mode" == random ]]; then
    db=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))') || return 1
    api=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))') || return 1
  else
    echo 'Unknown mode; use random or prompt.' >&2; return 1
  fi
  export "${prefix}_DB_PASSWORD=$db" "${prefix}_API_KEY=$api"
  echo "Credentials set in this shell for $env (not printed)."
}
if _configops_credentials "$@"; then
  unset -f _configops_credentials
else
  unset -f _configops_credentials
  return 1
fi
