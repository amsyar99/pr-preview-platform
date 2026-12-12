#!/usr/bin/env bash
# Create, list, and delete PR previews on the current Kubernetes cluster.
#
# Usage:
#   scripts/preview.sh create <pr-number> [image]   # default image: pr-sample:local
#   scripts/preview.sh delete <pr-number>
#   scripts/preview.sh list
#
# Each preview lives in its own namespace "pr-<number>", so delete removes all of it.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEMPLATE="$ROOT/k8s/preview.yaml"
DOMAIN="${PREVIEW_DOMAIN:-localtest.me}"
DEFAULT_IMAGE="pr-sample:local"

usage() {
  sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
  exit 1
}

require_pr() {
  local pr="${1:-}"
  if [[ ! "$pr" =~ ^[0-9]+$ ]]; then
    echo "error: PR number must be digits, got '${pr}'" >&2
    exit 1
  fi
}

cmd_create() {
  local pr="${1:-}"
  require_pr "$pr"
  local image="${2:-$DEFAULT_IMAGE}"

  echo "Creating preview pr-$pr from image $image"
  sed -e "s/PR_NUMBER/$pr/g" -e "s|IMAGE|$image|g" -e "s/DOMAIN/$DOMAIN/g" "$TEMPLATE" \
    | kubectl apply -f -

  kubectl rollout status "deployment/app" -n "pr-$pr" --timeout=120s

  # Ingress takes a few seconds to route a new host, so wait until the URL answers.
  local url="http://pr-$pr.$DOMAIN/" code=""
  for _ in $(seq 1 30); do
    code="$(curl -s -o /dev/null -w '%{http_code}' "$url" || true)"
    [[ "$code" == "200" ]] && break
    sleep 2
  done
  if [[ "$code" != "200" ]]; then
    echo "warning: $url did not return 200 (last: ${code:-none}); check ingress" >&2
    exit 1
  fi
  echo "Ready: $url"
}

cmd_delete() {
  local pr="${1:-}"
  require_pr "$pr"
  if ! kubectl get namespace "pr-$pr" >/dev/null 2>&1; then
    echo "No preview pr-$pr to delete."
    exit 0
  fi
  kubectl delete namespace "pr-$pr" --wait=true
  echo "Deleted preview pr-$pr"
}

cmd_list() {
  local found
  found="$(kubectl get namespaces -l preview=true -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}')"
  if [[ -z "$found" ]]; then
    echo "No previews running."
    return
  fi
  printf '%-12s %s\n' "PREVIEW" "URL"
  while read -r ns; do
    printf '%-12s %s\n' "$ns" "http://$ns.$DOMAIN/"
  done <<< "$found"
}

case "${1:-}" in
  create) shift; cmd_create "$@" ;;
  delete) shift; cmd_delete "$@" ;;
  list)   cmd_list ;;
  *)      usage ;;
esac
