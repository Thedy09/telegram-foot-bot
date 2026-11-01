#!/usr/bin/env bash
# Un passage : état distant à jour, publication, push. À lancer sous ci_with_lock.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
# shellcheck source=ci_publish_lock.sh
source "$root/scripts/ci_publish_lock.sh"

action="${1:?action manquante}"

ci_rebase_onto_main
python bot/update_fixtures.py --today \
  || echo "Calendrier ESPN indisponible — fixtures.json local."
python bot/bot.py --"$action"
ci_commit_and_push
