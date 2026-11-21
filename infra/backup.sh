#!/usr/bin/env bash
# Consistent online backup via Python's sqlite3 backup API, then copy to host.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
DEST="${1:-$ROOT/backups}"
mkdir -p "$DEST"
chmod 700 "$DEST"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
NAME="localloop-$STAMP.sqlite3"
COMPOSE=(docker compose --env-file .env -f infra/compose.yaml)
if [[ -z "$("${COMPOSE[@]}" ps -q core)" ]]; then
  echo 'Core container must be running for the online backup. Start the stack first.' >&2
  exit 1
fi
"${COMPOSE[@]}" exec -T core python - "$NAME" <<'PYBACKUP'
from pathlib import Path
from sqlite3 import connect
import sys
name = sys.argv[1]
if not name.startswith('localloop-') or not name.endswith('.sqlite3') or '/' in name:
    raise SystemExit('Invalid backup filename')
src = Path('/var/lib/localloop/localloop.sqlite3')
dst = Path('/var/lib/localloop') / name
if not src.is_file():
    raise SystemExit('No database found; nothing to back up')
with connect(f'file:{src}?mode=ro', uri=True) as source:
    with connect(str(dst)) as target:
        source.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise SystemExit('Backup integrity check failed')
print(f'Backup snapshot prepared: {dst}')
PYBACKUP
"${COMPOSE[@]}" cp "core:/var/lib/localloop/$NAME" "$DEST/$NAME"
chmod 600 "$DEST/$NAME"
"${COMPOSE[@]}" exec -T core python -c 'import pathlib,sys; (pathlib.Path("/var/lib/localloop")/sys.argv[1]).unlink()' "$NAME"
echo "Verified SQLite snapshot saved to $DEST/$NAME"
echo 'Copy this file to another device; a backup on the same STB is not sufficient.'
