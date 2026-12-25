#!/bin/bash
# On a machine that cannot be reached from outside, for example a laptop: count here, send the rows to the coordinator.
# Settings in ~/.config/tokenmax/send.env:
#   TOKENMAX_CONFIG, TOKENMAX_DATA   settings and ledger for this job only (this machine's own sources)
#   NAME                             this machine's name in the coordinator's settings, where it has "push": MINUTES
#   TO=(ssh user@coordinator)        how to reach the coordinator
#   TOKENMAX                         path of tokenmax.py over there
set -euo pipefail; set -a; . ~/.config/tokenmax/send.env; set +a
here=$(dirname "$(readlink -f "$0")")/..; stamp=$TOKENMAX_DATA/sent
python3 "$here/tokenmax.py" --refresh --plain | grep FAILED || true
# everything once a day, otherwise the last two days: the coordinator already knows the IDs, so nothing counts twice
days=2; [ "$(cat "$stamp" 2>/dev/null)" = "$(date +%F)" ] || days=4000
if python3 "$here/tokenmax.py" --export $days | gzip -1 | "${TO[@]}" "gunzip | python3 $TOKENMAX --import '$NAME'"; then date +%F > "$stamp"
else echo "coordinator not reachable, trying again next time"; fi
