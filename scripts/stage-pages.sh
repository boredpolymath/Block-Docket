#!/usr/bin/env bash
# Stage only the public runtime files in a fresh directory.
set -euo pipefail

destination=${1:?Usage: bash scripts/stage-pages.sh NEW_DIRECTORY}
project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

mkdir -p -- "$(dirname -- "$destination")"
mkdir -- "$destination"
cp -- "$project/outputs/Crypto Research Dashboard.html" "$destination/index.html"
cp -- "$project/outputs/analytics.js" "$project/outputs/analytics.css" "$project/outputs/block-docket-worker.js" "$project/outputs/block-docket.webmanifest" "$project/LICENSE" "$project/THIRD_PARTY_NOTICES.md" "$destination/"
cp -R -- "$project/outputs/block-docket-icons" "$destination/"
