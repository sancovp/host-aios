#!/bin/bash
# Brave Search via its REST API. The key comes from the environment (BRAVE_API_KEY), never from this file.
# A failed call says what failed and what to do, so a refusal by the service is never read as "no results".

ENDPOINT="https://api.search.brave.com/res/v1/web/search"

if [[ -z "${BRAVE_API_KEY:-}" ]]; then
  echo "brave-search: BRAVE_API_KEY is not set — export it in the environment the session runs with" >&2
  exit 1
fi

query="$*"
if [[ -z "$query" ]]; then
  echo "Usage: brave_search.sh \"your query here\""
  exit 1
fi

response=$(curl -s -G "$ENDPOINT" -w '\n%{http_code}' \
  -H "X-Subscription-Token: $BRAVE_API_KEY" \
  --data-urlencode "q=$query" \
  -H "Accept: application/json")
status="${response##*$'\n'}"
body="${response%$'\n'*}"

if [[ "$status" != "200" ]]; then
  case "$status" in
    401|403|422) echo "brave-search: HTTP $status — BRAVE_API_KEY was refused; set a valid key in the environment" >&2 ;;
    429)     echo "brave-search: HTTP 429 — the rate limit is reached; wait, then search again" >&2 ;;
    000)     echo "brave-search: no response — the network or the service failed; try once more, then use another search" >&2 ;;
    *)       echo "brave-search: HTTP $status — the service failed; try once more, then use another search" >&2 ;;
  esac
  exit 1
fi

printf '%s' "$body" | python3 -c "
import json, sys
data = json.load(sys.stdin)
results = data.get('web', {}).get('results', [])
if not results:
    print('No results found.')
    sys.exit(0)
for r in results:
    print(f\"TITLE: {r.get('title','')}\")
    print(f\"URL: {r.get('url','')}\")
    print(f\"DESC: {r.get('description','')}\")
    print('---')
"
