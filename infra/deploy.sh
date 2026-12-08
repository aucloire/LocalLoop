#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

STATE=/mnt/stb-storage/localloop-deploy
SECRETS=/mnt/stb-storage/localloop/.env
VOLUME=localloop_sqlite-data
REPO=https://github.com/aucloire/LocalLoop
API=https://api.github.com/repos/aucloire/LocalLoop/releases/latest
DB=/var/lib/localloop/localloop.sqlite3

mountpoint -q /mnt/stb-storage || { echo 'Deployment storage is not mounted.' >&2; exit 1; }
[[ -f "$SECRETS" && ! -L "$SECRETS" ]] || { echo 'Private environment file is missing.' >&2; exit 1; }
mkdir -p "$STATE/releases" "$STATE/backups"
exec 9>"$STATE/deploy.lock"
flock -n 9 || exit 0
unset LOCALLOOP_CORE_IMAGE LOCALLOOP_INTEGRATION_IMAGE LOCALLOOP_GATEWAY_IMAGE COMPOSE_PROFILES COMPOSE_FILE

fetch() {
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --connect-timeout 10 --max-time 60 "$1"
}

compose() {
    local release=$1
    shift
    docker compose --parallel 1 -p localloop --env-file "$SECRETS" --env-file "$release/images.env" \
        -f "$release/compose.yaml" -f "$release/compose.stb.yaml" "$@"
}

require_options() {
    local release=$1 command=$2 options option
    shift 2
    options=$(compose "$release" "$command" --help) || return 1
    for option in "$@"; do
        if ! grep -Eq -- "(^|[[:space:],])${option}([[:space:]=,]|$)" <<< "$options"; then
            echo "Installed Docker Compose does not support $command $option; upgrade Compose before deployment." >&2
            return 1
        fi
    done
}

verify_images() {
    local release=$1 image
    while IFS='=' read -r _ image; do
        docker image inspect "$image" >/dev/null || return 1
    done < "$release/images.env"
}

health() {
    curl --fail --silent --show-error --max-time 5 http://127.0.0.1:8765/api/health >/dev/null &&
        curl --fail --silent --show-error --max-time 5 http://127.0.0.1:8765/api/context/health >/dev/null
}

release_json=$(fetch "$API")
tag=$(python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["tag_name"] if not r["draft"] and not r["prerelease"] else "")' <<< "$release_json")
[[ "$tag" =~ ^deploy-[0-9a-f]{40}$ ]] || { echo 'Latest release is not an approved deployment.' >&2; exit 1; }
current=$(cat "$STATE/current" 2>/dev/null || true)
[[ "$current" != "$tag" ]] || exit 0
if [[ -f "$STATE/failed-$tag" ]]; then
    echo "Release $tag failed previously; operator review is required."
    exit 0
fi
if [[ -f "$STATE/maintenance" ]]; then
    echo 'An interrupted or unsuccessful deployment requires operator review.' >&2
    exit 1
fi
[[ -z "$current" || "$current" =~ ^deploy-[0-9a-f]{40}$ ]] || exit 1
[[ $(uname -m) == aarch64 && $(getconf LONG_BIT) == 64 ]] || { echo 'Expected a 64-bit ARM STB.' >&2; exit 1; }
[[ $(awk '/MemAvailable:/ {print $2}' /proc/meminfo) -ge 409600 ]] || { echo 'Less than 400 MiB of RAM is available.' >&2; exit 1; }
[[ $(df -Pk "$STATE" | awk 'END {print $4}') -ge 2097152 ]] || { echo 'Less than 2 GiB of deployment storage is available.' >&2; exit 1; }
[[ $(df -Pk / | awk 'END {print $4}') -ge 262144 ]] || { echo 'System partition is low on space.' >&2; exit 1; }
[[ $(docker info --format '{{.DockerRootDir}}') == /mnt/stb-storage/docker ]] || { echo 'Docker storage is not on the expected external mount.' >&2; exit 1; }
docker volume inspect "$VOLUME" >/dev/null
[[ $(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/var/lib/localloop"}}{{.Name}}{{end}}{{end}}' localloop-core-1) == "$VOLUME" ]] || {
    echo 'Existing Core does not use the expected volume; refusing deployment.' >&2; exit 1;
}
[[ -z $(docker ps -q --filter label=com.docker.compose.project=localloop --filter label=com.docker.compose.service=tunnel) ]] || {
    echo 'A Docker tunnel is active; this deployment expects native cloudflared.' >&2; exit 1;
}

candidate="$STATE/releases/$tag"
mkdir -p "$candidate"
for file in images.env compose.yaml compose.stb.yaml; do
    fetch "$REPO/releases/download/$tag/$file" > "$candidate/$file.tmp"
    mv "$candidate/$file.tmp" "$candidate/$file"
done
python3 - "$candidate/images.env" <<'PY'
import re, sys
from pathlib import Path
expected = {"CORE", "INTEGRATION", "GATEWAY"}
for line in Path(sys.argv[1]).read_text().splitlines():
    match = re.fullmatch(r"LOCALLOOP_(CORE|INTEGRATION|GATEWAY)_IMAGE=ghcr\.io/aucloire/localloop-([a-z]+)@sha256:[0-9a-f]{64}", line)
    if not match or match[1] not in expected or match[1].lower() != match[2]:
        raise SystemExit("Invalid release image manifest")
    expected.remove(match[1])
if expected:
    raise SystemExit("Incomplete release image manifest")
PY
compose "$candidate" config --quiet
require_options "$candidate" run --rm --no-deps -T --entrypoint
require_options "$candidate" up --no-build --pull --wait --wait-timeout
compose "$candidate" pull core integration gateway
verify_images "$candidate"
[[ $(awk '/MemAvailable:/ {print $2}' /proc/meminfo) -ge 409600 ]] || { echo 'Available RAM fell below 400 MiB during image pull.' >&2; exit 1; }
[[ $(df -Pk "$STATE" | awk 'END {print $4}') -ge 1048576 ]] || { echo 'Less than 1 GiB remains for backups and migration.' >&2; exit 1; }
core_image=$(sed -n 's/^LOCALLOOP_CORE_IMAGE=//p' "$candidate/images.env")

paused=0
recover() {
    local status=$?
    trap - EXIT
    if (( status != 0 && paused == 1 )); then
        echo "Deployment $tag failed. No database snapshot will be restored automatically." >&2
        touch "$STATE/failed-$tag"
        compose "$candidate" stop gateway integration core || true
        if [[ -n "$current" && -f "$STATE/releases/$current/images.env" ]]; then
            old="$STATE/releases/$current"
            if verify_images "$old" &&
                compose "$old" run --rm --no-deps -T core python -m app.cli.migrate --database "$DB" --check &&
                compose "$old" up -d --no-build --pull never --wait --wait-timeout 120 core integration gateway && health; then
                rm -f "$STATE/maintenance"
                echo "Previous compatible release $current is running." >&2
            else
                compose "$old" stop gateway integration core || true
                echo 'Automatic recovery is unsafe or unsuccessful. Operator review required.' >&2
            fi
        fi
    fi
    exit "$status"
}
trap recover EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf '%s\n' "$tag" > "$STATE/maintenance"
paused=1
compose "$candidate" stop gateway integration core

backup="$STATE/backups/localloop-$(date -u +%Y%m%dT%H%M%SZ)-${tag:7:12}.sqlite3"
docker run --rm --pull never --network none --read-only --memory 256m --cpus 0.5 --pids-limit 64 \
    --cap-drop ALL --security-opt no-new-privileges=true --user 10001:10001 \
    --mount "type=volume,source=$VOLUME,target=/var/lib/localloop" \
    -i "$core_image" python - > "$backup.tmp" <<'PY'
import os, shutil, sqlite3, sys, tempfile
from pathlib import Path
source = Path('/var/lib/localloop/localloop.sqlite3')
if not source.is_file():
    raise SystemExit('Production database is missing')
fd, target = tempfile.mkstemp(prefix='.release-backup-', dir=source.parent)
os.close(fd)
try:
    with sqlite3.connect(f'file:{source}?mode=ro', uri=True) as original:
        with sqlite3.connect(target) as snapshot:
            original.backup(snapshot)
            if snapshot.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise SystemExit('Backup integrity check failed')
    with open(target, 'rb') as snapshot:
        shutil.copyfileobj(snapshot, sys.stdout.buffer)
finally:
    os.unlink(target)
PY
[[ -s "$backup.tmp" ]]
python3 - "$backup.tmp" <<'PY'
import sqlite3, sys
from pathlib import Path
with sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + '?mode=ro', uri=True) as db:
    if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
        raise SystemExit('Host backup integrity check failed')
PY
mv "$backup.tmp" "$backup"
echo "Verified backup: $backup"
compose "$candidate" run --rm --no-deps -T core python -m app.cli.migrate --database "$DB"
compose "$candidate" run --rm --no-deps -T core python -m app.cli.migrate --database "$DB" --check
compose "$candidate" up -d --no-build --pull never --wait --wait-timeout 120 core integration
compose "$candidate" run --rm --no-deps -T --entrypoint nginx gateway -t -c /etc/nginx/nginx.conf
compose "$candidate" up -d --no-build --pull never --wait --wait-timeout 120 gateway
health
printf '%s\n' "$tag" > "$STATE/current.tmp"
mv "$STATE/current.tmp" "$STATE/current"
paused=0
rm -f "$STATE/maintenance"
echo "Deployed $tag. Copy the database backup to a separate device."
