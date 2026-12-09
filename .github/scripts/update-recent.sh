#!/usr/bin/env bash
# Write the 5 most recently pushed own public repos between the markers in README.md
set -euo pipefail

OWNER="${OWNER:?OWNER fehlt}"
readme="README.md"

starts=$( (grep -oF '<!-- RECENT:START -->' "$readme" || true) | wc -l )
ends=$( (grep -oF '<!-- RECENT:END -->' "$readme" || true) | wc -l )
if [ "$starts" -ne 1 ] || [ "$ends" -ne 1 ]; then
  echo "README.md must contain exactly one RECENT:START and one RECENT:END marker (found start=$starts end=$ends)" >&2
  exit 1
fi
start_line=$(grep -nF '<!-- RECENT:START -->' "$readme" | cut -d: -f1)
end_line=$(grep -nF '<!-- RECENT:END -->' "$readme" | cut -d: -f1)
if [ "$start_line" -ge "$end_line" ]; then
  echo "RECENT:START must come before RECENT:END in README.md" >&2
  exit 1
fi

LIST="$(gh api "users/${OWNER}/repos?sort=pushed&per_page=30" --jq '
  map(select(.private == false and .fork == false and .archived == false and .name != "'"${OWNER}"'"))
  | .[:5][]
  | .description = ((.description // "") | gsub("[\\r\\n]+"; " ") | gsub("^\\s+|\\s+$"; ""))
  | .description = (if .description == "" then "no description" else .description end)
  | "- [**\(.name)**](\(.html_url)) — \(.description)"
')"
if [ -z "$LIST" ]; then
  echo "No public repositories returned for ${OWNER}; refusing to write an empty section" >&2
  exit 1
fi

export LIST
tmp="$(mktemp ./README.md.XXXXXX)"
trap 'rm -f "$tmp"' EXIT
awk '
  /<!-- RECENT:START -->/ { print; print ENVIRON["LIST"]; skip=1; next }
  /<!-- RECENT:END -->/   { skip=0 }
  !skip { print }
' "$readme" > "$tmp"
chmod 644 "$tmp"
mv "$tmp" "$readme"
