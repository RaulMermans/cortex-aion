#!/usr/bin/env bash
# Checks a running public demonstration from the outside, as an anonymous visitor.
# usage: scripts/verify_public_demo.sh <base url> [public origin]
# The origin differs from the base url only for a local container behind no HTTPS ingress.
set -euo pipefail
base="${1%/}"; origin="${2:-$base}"
api="$base/cortex/api/v1"
jar="$(mktemp)"; other="$(mktemp)"; trap 'rm -f "$jar" "$other"' EXIT
fail() { echo "FAILED: $1" >&2; exit 1; }
status() { curl -s --max-time 90 -o /dev/null -w '%{http_code}' "$@"; }
expect() { local want="$1" what="$2"; shift 2; local got; got="$(status "$@")"; [[ "$got" == "$want" ]] || fail "$what: expected $want, got $got"; }
# The Secure cookie is replayed by hand so the same check works on a local http container.
session() { sed -nE 's/^[Ss]et-[Cc]ookie: (cortex_demo=[^;]+).*/\1/p' "$1" | tr -d '\r'; }

curl -fsS --max-time 90 -D "$jar" -o /dev/null "$api/health" || fail "demonstration reachable"
grep -qi '^x-cortex-profile: public-demo' "$jar" || fail "API runs the public profile"
expect 200 "entry page" "$base/"
expect 200 "Command Center page" "$base/w/horizon-hospitality/overview"

names="$(curl -fsS "$api/workspaces" | jq -r '[.. | objects | .slug? // empty] | unique | join(",")')"
[[ "$names" == horizon-hospitality ]] || fail "only the synthetic workspace exists: $names"
workspace="$(curl -fsS "$api/workspaces/slug/horizon-hospitality" | jq -er .id)"
w="$api/workspaces/$workspace"
curl -fsS "$w/dashboard" | jq -e '[.widgets[] | select(.type == "metric") | .payload.value] | any(. != null)' >/dev/null || fail "calculated figures"

json=(-H 'Content-Type: application/json' -H "Origin: $origin")
for path in "$w/connections" "$w/datasets" "$w/agent/conversations" "$w/data-quality" "$w/pipelines" \
  "$api/workspaces/slug/retailsur" "$api/integrations/bindings" "$base/cortex/api/v1/openapi.json"; do
  got="$(status "$path")"; [[ "$got" == 403 || "$got" == 404 ]] || fail "$path answered $got"
done
for path in /w/retailsur/overview /cortex/docs /cortex/api/investigation /cortex/openapi.json /_next/image /cortex/api/v1/%2e%2e/%2e%2e/openapi.json; do
  expect 404 "$path" --path-as-is "$base$path"
done
expect 403 "sending to Aion" -X POST "${json[@]}" -d '{"message":"hello"}' "$w/agent/conversations"
expect 403 "creating a workspace" -X POST "${json[@]}" -d '{"name":"x"}' "$api/workspaces"
expect 403 "changing the ontology" -X PUT "${json[@]}" -d '{}' "$w/ontology"
expect 403 "change from another site" -X POST -H 'Content-Type: application/json' -H 'Origin: https://other.invalid' -d '{"title":"x"}' "$w/investigations"
expect 403 "forged owner identity gives nothing" -H 'X-MS-CLIENT-PRINCIPAL-ID: owner' "$w/connections"

# A body without a stated length could otherwise hide a second request.
expect 411 "body without a length" --http1.1 -X GET -H 'Transfer-Encoding: chunked' --data x "$base/"

# One visitor's change is theirs alone, and reset removes it.
id="$(curl -fsS -D "$other" -X POST "${json[@]}" -d '{"title":"Public demo check"}' "$w/investigations" | jq -er .id)"
cookie="$(session "$other")"
[[ -n "$cookie" ]] || fail "visitor session cookie"
grep -qiE '^set-cookie: .*HttpOnly.*SameSite=Strict' "$other" || fail "cookie is protected"
expect 200 "visitor reads their own case" -H "Cookie: $cookie" "$w/investigations/$id"
expect 404 "another visitor cannot read it" "$w/investigations/$id"
expect 200 "reset" -X POST "${json[@]}" -H "Cookie: $cookie" -d '{}' "$api/demo/reset"
expect 404 "reset forgets the case" -H "Cookie: $cookie" "$w/investigations/$id"
echo "Public demonstration checks passed."
