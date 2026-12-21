#!/usr/bin/env bash
# Print the body of the "## [VERSION]" section of CHANGELOG.md (exit 1 if missing).
set -euo pipefail
version="${1:?usage: changelog-section.sh VERSION}"
cd "$(dirname "$0")/.."
out=$(awk -v v="## [$version]" '
  index($0, v) == 1 { found = 1; next }
  found && /^## \[/ { exit }
  found { print }
' CHANGELOG.md)
if ! grep -q '[^[:space:]]' <<<"$out"; then
    echo "changelog-section: no section for version $version" >&2
    exit 1
fi
printf '%s\n' "$out"
