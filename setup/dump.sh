#!/bin/bash
# Saves the state of this machine to the repo.

dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
status=0

for script in "$dir/dump"/*.sh; do
  bash "$script" || status=1
done
exit "$status"
