#!/bin/bash
# On the coordinator: read every machine, write the public totals, push them to the branch "data" of a GitHub repository.
# The branch always has exactly one commit, so it does not grow. Settings in ~/.config/tokenmax/publish.env:
#   REPO=/path/to/a/clone            only used for its remote and its login, its files are not touched
#   OUT=/path/to/a/folder            keeps the public files
set -euo pipefail; . ~/.config/tokenmax/publish.env
here=$(dirname "$(readlink -f "$0")")/..; t() { python3 "$here/tokenmax.py" "$@"; }
year=$(python3 -c "import json,os; print(json.load(open(os.path.expanduser('~/.config/tokenmax/config.json')))['year'])")
mkdir -p "$OUT"; final=$OUT/tokens-$year.json
[ -e "$OUT/.final-$year" ] && { echo "$year is final and published"; exit 0; }
if [ "$(date +%Y)" -gt "$year" ]; then t --archive --plain || true; else t --refresh --plain || true; fi  # a machine that is off is no error here
t --publish "$OUT/tokens.json"
grep -q '"status": "final"' "$OUT/tokens.json" && cp "$OUT/tokens.json" "$final"
cd "$REPO"; tree=$(cd "$OUT" && for f in tokens*.json; do printf '100644 blob %s\t%s\n' "$(git -C "$REPO" hash-object -w "$OUT/$f")" "$f"; done | git -C "$REPO" mktree)
commit=$(git commit-tree "$tree" -m "data: token totals"); git push -q --force origin "$commit:refs/heads/data"
if [ -e "$final" ]; then git push -q origin "$commit:refs/tags/final-$year"; touch "$OUT/.final-$year"; fi
echo "published $(grep -m1 '"total"' "$OUT/tokens.json" | tr -dc 0-9) tokens"
