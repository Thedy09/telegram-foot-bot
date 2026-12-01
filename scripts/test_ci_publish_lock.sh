#!/usr/bin/env bash
# Verrou + rebase : deux clones, un seul push, pas d'écrasement en cas de conflit.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=ci_publish_lock.sh
source "$root/scripts/ci_publish_lock.sh"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

bare="$tmp/bare.git"
git init --bare -b main "$bare" >/dev/null
# Comme GitHub : un push qui n'est pas un fast-forward est refusé.
git --git-dir="$bare" config receive.denyNonFastForwards true

clone_one() {
  local dir="$1"
  git clone "$bare" "$dir" >/dev/null
  git -C "$dir" config user.email "lock-test@example.com"
  git -C "$dir" config user.name "lock-test"
}

commit_state() {
  local dir="$1" value="$2"
  mkdir -p "$dir/bot/state"
  printf '%s\n' "$value" > "$dir/bot/state/programme_state.json"
  printf '%s\n' "$value" > "$dir/bot/fixtures.json"
  git -C "$dir" add -- bot/state bot/fixtures.json
  git -C "$dir" commit -m "init ${value}" >/dev/null
}

clone_one "$tmp/a"
commit_state "$tmp/a" "base"
git -C "$tmp/a" push origin main >/dev/null
clone_one "$tmp/b"
clone_one "$tmp/c"

export LOCK_REMOTE="$bare"
export LOCK_WAIT_SECONDS=3
export LOCK_POLL_SECONDS=1
export LOCK_TTL_SECONDS=30
export LOCK_PUSH_ATTEMPTS=2
export LOCK_PUSH_RETRY_SLEEP=0

(
  cd "$tmp/a"
  ci_acquire_lock
)
echo "acquire A ok"

set +e
(
  cd "$tmp/b"
  ci_acquire_lock
)
status=$?
set -e
if [ "$status" -eq 0 ]; then
  echo "B a pris un verrou déjà tenu" >&2
  exit 1
fi
echo "acquire B refusé tant que A tient le verrou"

(
  cd "$tmp/a"
  ci_release_lock
)
(
  cd "$tmp/b"
  ci_acquire_lock
  ci_release_lock
)
echo "B prend le verrou après relâche"

# Verrou périmé : A le reprend sans attendre le titulaire.
old="$(
  cd "$tmp/a"
  blob="$(printf '%s\n' stale | git hash-object -w --stdin)"
  tree="$(printf '100644 blob %s\tlock\n' "$blob" | git mktree)"
  GIT_AUTHOR_DATE='2000-01-01T00:00:00Z' \
    GIT_COMMITTER_DATE='2000-01-01T00:00:00Z' \
    git commit-tree "$tree" -m "lock stale"
)"
git -C "$tmp/a" push "$bare" "${old}:refs/heads/${LOCK_BRANCH}" >/dev/null
(
  cd "$tmp/b"
  ci_acquire_lock
)
msg="$(git --git-dir="$bare" log -1 --format=%s "$LOCK_BRANCH")"
case "$msg" in
  "lock stale")
    echo "le verrou périmé n'a pas été repris" >&2
    exit 1
    ;;
esac
(
  cd "$tmp/b"
  ci_release_lock
)
echo "verrou périmé repris"

# A pousse un état. B est resté sur la base commune et modifie les mêmes
# lignes : le rebase conflictuel ne doit pas écraser main.
(
  cd "$tmp/a"
  ci_acquire_lock
  printf '%s\n' '{"owner":"A"}' > bot/state/programme_state.json
  ci_commit_and_push
  ci_release_lock
)
(
  cd "$tmp/b"
  printf '%s\n' '{"owner":"B"}' > bot/state/programme_state.json
)
set +e
(
  cd "$tmp/b"
  ci_acquire_lock
  ci_commit_and_push
)
status=$?
set -e
if [ "$status" -eq 0 ]; then
  echo "le push conflictuel aurait dû échouer" >&2
  exit 1
fi
(
  cd "$tmp/b"
  ci_release_lock
)
if [ -d "$tmp/b/.git/rebase-merge" ] || [ -d "$tmp/b/.git/rebase-apply" ]; then
  echo "rebase laissé en cours" >&2
  exit 1
fi
remote="$(git --git-dir="$bare" show main:bot/state/programme_state.json)"
if [ "$remote" != '{"owner":"A"}' ]; then
  echo "main écrasé : $remote" >&2
  exit 1
fi
echo "conflit : main inchangé"

# c a été cloné sur la base, avant le push de A.
(
  cd "$tmp/c"
  ci_rebase_onto_main >/dev/null
)
got="$(tr -d '\n' < "$tmp/c/bot/state/programme_state.json")"
if [ "$got" != '{"owner":"A"}' ]; then
  echo "fast-forward manqué : $got" >&2
  exit 1
fi
echo "clone en retard avancé"

# Débounce Render : un main ancien déploie, le commit suivant saute.
bare2="$tmp/bare2.git"
git init --bare -b main "$bare2" >/dev/null
git --git-dir="$bare2" config receive.denyNonFastForwards true
olddir="$tmp/old"
git clone "$bare2" "$olddir" >/dev/null
git -C "$olddir" config user.email "lock-test@example.com"
git -C "$olddir" config user.name "lock-test"
mkdir -p "$olddir/bot/state"
printf 'old\n' > "$olddir/bot/state/programme_state.json"
printf 'old\n' > "$olddir/bot/fixtures.json"
git -C "$olddir" add -- bot/state bot/fixtures.json
GIT_AUTHOR_DATE='2020-01-01T00:00:00Z' \
  GIT_COMMITTER_DATE='2020-01-01T00:00:00Z' \
  git -C "$olddir" commit -m "init old" >/dev/null
git -C "$olddir" push origin main >/dev/null
(
  cd "$olddir"
  LOCK_REMOTE="$bare2" RENDER_DEPLOY_INTERVAL_SECONDS=1200
  printf 'new\n' > bot/state/programme_state.json
  ci_commit_and_push
)
msg="$(git --git-dir="$bare2" log -1 --format=%s main)"
case "$msg" in
  *"[skip render]"*)
    echo "un commit déployable ancien ne doit pas sauter Render : $msg" >&2
    exit 1
    ;;
esac
(
  cd "$olddir"
  LOCK_REMOTE="$bare2" RENDER_DEPLOY_INTERVAL_SECONDS=1200
  printf 'newer\n' > bot/state/programme_state.json
  ci_commit_and_push
)
msg="$(git --git-dir="$bare2" log -1 --format=%s main)"
case "$msg" in
  *"[skip render]"*) ;;
  *)
    echo "le second commit doit sauter Render : $msg" >&2
    exit 1
    ;;
esac
echo "débounce Render ok"
echo "ok"
