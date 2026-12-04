#!/bin/zsh
cd -- "${0:A:h}" || exit 1
dashboard="$PWD/outputs/Crypto Research Dashboard.html"
catalog="$PWD/outputs/ico-catalog.local.js"

open "$dashboard"
if [[ ! -f "$catalog" ]] || (( $(date +%s) - $(stat -f %m "$catalog") >= 21600 )); then
  PYTHONDONTWRITEBYTECODE=1 python3 scripts/refresh-ico-catalog.py --local "$catalog"
fi
