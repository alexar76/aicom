#!/usr/bin/env bash
# One monthly run of the protocol-revision reading on the HISTOR host (histor-revstudy.timer, 24th of the month,
# 21:00 UTC: the day and hour of the first run, 2026-12-24).
#
#   1. targets: remote servers the log read successfully in the two days before, at most 20 per host (targets.sql,
#      read-only, in the log's database container);
#   2. six readings of each (revision_study.py in the image the log runs right now, so the reader is HISTOR's own:
#      same User-Agent, robots.txt rules and limits; 1.5 GB, 2 CPUs, low CPU weight);
#   3. a second pass over the servers whose readings disagree;
#   4. pack, analyze, compare with the run before, one line in $ROOT/monthly.jsonl (monthly.py finish).
#
# Lists tools, calls none; writes nothing to HISTOR's database. A run that failed is taken up again where it stopped
# (the service retries; revision_study.py skips servers it already read). Containers are started with --rm, so
# nothing of the job stays in `docker ps -a`. LIMIT=n reads only the first n targets (for a trial in another ROOT).
set -euo pipefail
[ -f /etc/default/histor-revstudy ] && . /etc/default/histor-revstudy
ROOT="${ROOT:-/var/lib/histor-revstudy}"
LIB="${LIB:-/usr/local/lib/histor-revstudy}"
LOG_CONTAINER="${LOG_CONTAINER:-histor-log-v2-log-1}"   # the image to read with
DB_CONTAINER="${DB_CONTAINER:-histor-log-v2-db-1}"      # where targets.sql runs
WORKERS="${WORKERS:-20}"
LIMIT="${LIMIT:-0}"
NAME="${NAME:-histor-revstudy-monthly}"

mkdir -p "$ROOT/runs"
exec 9>"$ROOT/.lock"
flock -n 9 || { echo "another run holds $ROOT/.lock; nothing to do"; exit 0; }

# An unfinished run first (it has raw/ and no summary.json), else today's (UTC).
DAY=""
for d in "$ROOT"/runs/*/; do
  [ -d "${d}raw" ] && [ ! -f "${d}summary.json" ] && DAY="$(basename "$d")"
done
DAY="${DAY:-$(date -u +%F)}"
RUN="$ROOT/runs/$DAY"
RAW="$RUN/raw"
if [ -f "$RUN/summary.json" ]; then echo "$DAY is done already"; exit 0; fi
mkdir -p "$RAW"
echo "$(date -u +%FT%TZ) run $DAY in $RUN"

# The image is fixed at the first attempt, so a resumed run reads with the same reader.
[ -s "$RAW/image.txt" ] || docker inspect -f '{{.Config.Image}}' "$LOG_CONTAINER" > "$RAW/image.txt"
IMAGE="$(cat "$RAW/image.txt")"

if [ ! -s "$RAW/targets.tsv" ]; then
  SINCE="$(date -u -d "$DAY -2 days" +%Y-%m-%dT00:00:00Z)"
  docker exec -i "$DB_CONTAINER" sh -c \
    'psql -X -q -At -F "$(printf "\t")" -v ON_ERROR_STOP=1 -v since="$1" -U "$POSTGRES_USER" -d "$POSTGRES_DB"' sh "$SINCE" \
    < "$LIB/targets.sql" > "$RAW/targets.all"
  [ "$(awk -F'\t' 'NF != 2' "$RAW/targets.all" | wc -l)" = 0 ] || { echo "targets: a line is not id<TAB>endpoint" >&2; exit 1; }
  if [ "$LIMIT" -gt 0 ]; then head -n "$LIMIT" "$RAW/targets.all" > "$RAW/targets.tsv"; else cp "$RAW/targets.all" "$RAW/targets.tsv"; fi
  rm -f "$RAW/targets.all"
  N="$(wc -l < "$RAW/targets.tsv")"
  echo "targets: $N servers read successfully since $SINCE"
  if [ "$LIMIT" -eq 0 ] && [ "$N" -lt 5000 ]; then echo "too few targets for a run; is the log reading?" >&2; rm -f "$RAW/targets.tsv"; exit 1; fi
fi

# The job's own container of an interrupted attempt, if the daemon kept it.
if [ -n "$(docker ps -aq --filter "name=^${NAME}$" --filter status=exited --filter status=created --filter status=dead)" ]; then
  docker rm -v "$NAME" > /dev/null
fi
in_image() {  # memory limit, then the python arguments
  local memory="$1"; shift
  docker run --rm --user 0 --name "$NAME" --memory "$memory" --cpus 2 --cpu-shares 256 \
    -v "$ROOT":/data -v "$LIB":/kit:ro --entrypoint python "$IMAGE" "$@"
}
WORK="/data/runs/$DAY/raw"

in_image 1500m /kit/revision_study.py "$WORK/targets.tsv" "$WORK/out" --workers "$WORKERS"
[ -s "$RAW/confirm.tsv" ] || in_image 1500m /kit/monthly.py confirm-targets "$WORK"
in_image 1500m /kit/revision_study.py "$WORK/confirm.tsv" "$WORK/out-confirm" --workers 12
in_image 3g /kit/monthly.py finish /data "$DAY"
echo "$(date -u +%FT%TZ) run $DAY done"
