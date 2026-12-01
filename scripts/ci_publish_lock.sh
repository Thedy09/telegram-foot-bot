#!/usr/bin/env bash
# Verrou de publication partagé par les workflows tick, programme et scores.
#
# GitHub Actions ne sait pas relâcher un groupe de concurrence pendant le
# sleep d'une boucle de plusieurs heures. Un groupe unique bloquerait le
# programme de 08:00 derrière le tick. Le verrou ne couvre donc qu'un
# passage (fetch, publication, push) : les boucles peuvent dormir en
# parallèle, mais une seule écrit l'état et poste.
#
# Le verrou est un commit orphelin sur refs/heads/foot-bot-lock. Le message
# porte un jeton : on ne supprime que le verrou qu'on a posé. Pas de
# --force, donc deux prises simultanées ne peuvent pas réussir toutes les deux.

: "${LOCK_REMOTE:=origin}"
: "${LOCK_BRANCH:=foot-bot-lock}"
: "${LOCK_TTL_SECONDS:=5400}"
: "${LOCK_WAIT_SECONDS:=1500}"
: "${LOCK_POLL_SECONDS:=20}"
: "${LOCK_PUSH_ATTEMPTS:=5}"
: "${LOCK_PUSH_RETRY_SLEEP:=2}"

export GIT_TERMINAL_PROMPT=0

_lock_token_file() {
  local top
  top="$(git rev-parse --show-toplevel 2>/dev/null || echo nogit)"
  top="${top//\//_}"
  printf '%s\n' "${TMPDIR:-/tmp}/foot-bot-lock-${top}"
}

_lock_ref() {
  printf '%s\n' "refs/remotes/ci-lock/lock"
}

ci_release_lock() {
  local token_file token msg ref
  token_file="$(_lock_token_file)"
  [ -f "$token_file" ] || return 0
  token="$(cat "$token_file")"
  rm -f "$token_file"
  if ! git fetch "$LOCK_REMOTE" \
      "+refs/heads/${LOCK_BRANCH}:$(_lock_ref)" >/dev/null 2>&1; then
    return 0
  fi
  ref="$(_lock_ref)"
  msg="$(git log -1 --format=%s "$ref" 2>/dev/null || true)"
  if [ "$msg" = "lock ${token}" ]; then
    git push "$LOCK_REMOTE" ":refs/heads/${LOCK_BRANCH}" >/dev/null 2>&1 || true
    echo "Verrou de publication relâché."
  fi
}

# 0 = pris, 1 = déjà tenu (le passage peut être sauté), 2 = pose impossible.
ci_acquire_lock() {
  local token deadline blob tree commit ref ts now age saw_lock deleted_stale
  # BASHPID + nanosecondes : $$ est partagé par les sous-shells, et deux
  # commits identiques feraient réussir le second push (« already up-to-date »).
  token="${GITHUB_RUN_ID:-local}-${BASHPID}-$(date +%s%N)-${RANDOM}"
  deadline=$((SECONDS + LOCK_WAIT_SECONDS))
  ref="$(_lock_ref)"
  while true; do
    saw_lock=0
    deleted_stale=0
    if git fetch "$LOCK_REMOTE" \
        "+refs/heads/${LOCK_BRANCH}:${ref}" >/dev/null 2>&1; then
      saw_lock=1
      ts="$(git log -1 --format=%ct "$ref" 2>/dev/null || echo 0)"
      now="$(date +%s)"
      age=$((now - ts))
      if [ "$age" -gt "$LOCK_TTL_SECONDS" ]; then
        echo "Verrou périmé (${age}s) — reprise."
        if git push "$LOCK_REMOTE" ":refs/heads/${LOCK_BRANCH}" >/dev/null 2>&1; then
          saw_lock=0
          deleted_stale=1
        fi
      fi
    fi
    blob="$(printf '%s\n' "$token" | git hash-object -w --stdin)"
    tree="$(printf '100644 blob %s\tlock\n' "$blob" | git mktree)"
    commit="$(git commit-tree "$tree" -m "lock ${token}")"
    if git push "$LOCK_REMOTE" "${commit}:refs/heads/${LOCK_BRANCH}" >/dev/null 2>&1; then
      printf '%s\n' "$token" > "$(_lock_token_file)"
      echo "Verrou de publication pris."
      return 0
    fi
    if [ "$saw_lock" -eq 0 ] && [ "$deleted_stale" -eq 0 ]; then
      echo "Impossible de poser le verrou de publication."
      return 2
    fi
    if [ "$SECONDS" -ge "$deadline" ]; then
      echo "Verrou occupé — ce passage est sauté."
      return 1
    fi
    echo "Une autre publication est en cours — nouvel essai dans ${LOCK_POLL_SECONDS}s."
    sleep "$LOCK_POLL_SECONDS"
  done
}

# Intègre origin/main. En cas de conflit, on abandonne : jamais de push
# qui écraserait programme_state.json ou match_stats.json.
ci_rebase_onto_main() {
  git fetch "$LOCK_REMOTE" "+refs/heads/main:refs/remotes/ci-lock/main"
  # rebase ne fast-forward pas une branche déjà contenue dans la cible.
  # Sans cet avance, le passage lirait un état périmé et pourrait republier.
  if git merge-base --is-ancestor HEAD refs/remotes/ci-lock/main; then
    git merge --ff-only refs/remotes/ci-lock/main
    return $?
  fi
  if git rebase refs/remotes/ci-lock/main; then
    return 0
  fi
  echo "Rebase refusé — on n'écrase pas main."
  git rebase --abort || true
  return 1
}

# Les commits d'état partent toutes les 3 à 5 min. Chacun lançait un deploy
# Render. Sur le plan Free, le deploy suivant démarre avant que le port du
# précédent soit vu : Render attend ~15 min puis échoue
# (« Port scan timeout reached, no open ports detected ») alors que
# l'application écoute déjà. On ne déclenche donc un deploy que si le
# précédent commit déployable a au moins RENDER_DEPLOY_INTERVAL_SECONDS.
# Les commits intermédiaires restent sur main ([skip ci] [skip render]) et
# partent avec le deploy suivant. 20 min couvre le timeout de 18 min.
: "${RENDER_DEPLOY_INTERVAL_SECONDS:=1200}"

_render_commit_suffix() {
  local ref last now age interval
  ref="refs/remotes/ci-lock/main"
  interval="${RENDER_DEPLOY_INTERVAL_SECONDS}"
  git fetch "$LOCK_REMOTE" "+refs/heads/main:${ref}" >/dev/null 2>&1 || true
  if ! git rev-parse --verify --quiet "$ref" >/dev/null 2>&1; then
    return 0
  fi
  last="$(git log -1 --format=%ct --grep='\[skip render\]' --invert-grep "$ref" 2>/dev/null || true)"
  if [ -z "$last" ]; then
    return 0
  fi
  now="$(date +%s)"
  age=$((now - last))
  if [ "$age" -lt "$interval" ]; then
    echo "Deploy Render sauté (${age}s < ${interval}s)." >&2
    printf ' [skip render]'
  fi
}

ci_commit_and_push() {
  local attempt suffix
  git add -- bot/state bot/fixtures.json
  if git diff --cached --quiet; then
    echo "Aucun changement — rien à committer."
    return 0
  fi
  suffix="$(_render_commit_suffix)"
  git commit -m "chore: état bot + pronos + calendrier [skip ci]${suffix}"
  attempt=1
  while [ "$attempt" -le "$LOCK_PUSH_ATTEMPTS" ]; do
    if ! ci_rebase_onto_main; then
      echo "Push annulé : l'état distant n'a pas pu être intégré."
      return 1
    fi
    if git push "$LOCK_REMOTE" HEAD:main; then
      return 0
    fi
    echo "Push refusé (essai ${attempt}/${LOCK_PUSH_ATTEMPTS})."
    if [ "$attempt" -eq "$LOCK_PUSH_ATTEMPTS" ]; then
      break
    fi
    sleep $((attempt * LOCK_PUSH_RETRY_SLEEP))
    attempt=$((attempt + 1))
  done
  echo "Push abandonné sans écraser main."
  return 1
}

# Lance une commande sous le verrou. Si le verrou n'est pas obtenu, le
# passage est sauté (code 0) pour laisser la boucle réessayer. Un échec
# de la commande est propagé, et le verrou est toujours relâché.
ci_with_lock() {
  local status
  set +e
  ci_acquire_lock
  status=$?
  set -e
  if [ "$status" -eq 1 ]; then
    return 0
  fi
  if [ "$status" -ne 0 ]; then
    return "$status"
  fi
  set +e
  "$@"
  status=$?
  set -e
  ci_release_lock || true
  return "$status"
}
