import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
TAG = 'deploy-' + 'a' * 40
PREVIOUS = 'deploy-' + 'b' * 40
pytestmark = pytest.mark.skipif(sys.platform != 'linux', reason='Linux STB shell simulation')


@pytest.fixture
def deployment(tmp_path):
    storage = tmp_path / 'storage'
    state = storage / 'localloop-deploy'
    state.mkdir(parents=True)
    repo = storage / 'localloop'
    repo.mkdir()
    (repo / '.env').write_text('LOCALLOOP_JWT_SECRET=ci-only\n')
    script = tmp_path / 'deploy.sh'
    script.write_text((ROOT / 'infra/deploy.sh').read_text().replace('/mnt/stb-storage', str(storage)))
    snapshot = tmp_path / 'snapshot.sqlite3'
    with sqlite3.connect(snapshot) as db:
        db.execute('CREATE TABLE example (id INTEGER)')
        db.execute('INSERT INTO example VALUES (1)')
    manifest = ''.join(f'LOCALLOOP_{name.upper()}_IMAGE=ghcr.io/aucloire/localloop-{name}@sha256:{"a" * 64}\n'
                       for name in ('core', 'integration', 'gateway'))
    binaries = tmp_path / 'bin'
    binaries.mkdir()
    trace = tmp_path / 'trace'
    fake = binaries / 'fake'
    fake.write_text(f'#!{sys.executable} -S\n' + '''import json, os, pathlib, sys
command = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
if command == 'mountpoint':
    sys.exit(0)
if command == 'uname':
    print('aarch64')
elif command == 'getconf':
    print('64')
elif command == 'awk':
    print('9999999')
elif command == 'df':
    print('storage')
elif command == 'curl':
    url = args[-1]
    if url.endswith('/releases/latest'):
        print(json.dumps({'tag_name': os.environ['TAG'], 'draft': False, 'prerelease': False}))
    elif url.endswith('/images.env'):
        print(os.environ['MANIFEST'], end='')
    elif url.endswith('.yaml'):
        print('services: {}')
    else:
        print('{"status":"ok"}')
elif command == 'docker':
    with open(os.environ['TRACE'], 'a') as out:
        out.write(json.dumps(args) + '\\n')
    if args[0] == 'info':
        print(os.environ['STORAGE'] + '/docker')
    elif args[0] == 'inspect':
        print('localloop_sqlite-data')
    elif args[0] == 'image' and args[1] == 'inspect':
        if os.environ.get('MISSING_IMAGE') == '1':
            sys.exit(1)
    elif args[0] == 'compose' and '--help' in args:
        if 'run' in args:
            print('  --rm   --no-deps   -T, --no-TTY   --entrypoint string')
        elif 'up' in args:
            print('  --no-build   --pull string   --wait')
            if os.environ.get('MISSING_WAIT_TIMEOUT') != '1':
                print('  --wait-timeout int')
    elif args[0] == 'compose' and 'run' in args and '--pull' in args:
        print('unknown flag: --pull', file=sys.stderr)
        sys.exit(16)
    elif args[0] == 'run':
        sys.stdout.buffer.write(pathlib.Path(os.environ['SNAPSHOT']).read_bytes())
    elif args[0] == 'compose' and 'app.cli.migrate' in args and '--check' not in args:
        if os.environ.get('FAIL_MIGRATION') == '1':
            sys.exit(1)
''')
    fake.chmod(0o755)
    for name in ('mountpoint', 'uname', 'getconf', 'awk', 'df', 'curl', 'docker'):
        (binaries / name).symlink_to(fake)
    env = dict(os.environ, PATH=f'{binaries}:{os.environ["PATH"]}', TAG=TAG, MANIFEST=manifest,
               TRACE=str(trace), STORAGE=str(storage), SNAPSHOT=str(snapshot))

    def run(**overrides):
        return subprocess.run(['bash', str(script)], env={**env, **overrides}, capture_output=True, text=True, timeout=30)

    def calls():
        return [json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []

    return state, run, calls


def test_release_backup_migration_and_noop(deployment):
    state, run, calls = deployment
    result = run()
    assert result.returncode == 0, result.stderr
    assert (state / 'current').read_text().strip() == TAG
    assert not (state / 'maintenance').exists()
    backups = list((state / 'backups').glob('*.sqlite3'))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as db:
        assert db.execute('SELECT id FROM example').fetchone() == (1,)
    commands = calls()
    pause = next(i for i, c in enumerate(commands) if 'stop' in c)
    snapshot = next(i for i, c in enumerate(commands) if c[0] == 'run')
    migrate = next(i for i, c in enumerate(commands) if 'app.cli.migrate' in c)
    assert pause < snapshot < migrate
    inspections = [i for i, c in enumerate(commands) if c[:2] == ['image', 'inspect']]
    assert len(inspections) == 3 and max(inspections) < pause
    assert all('--pull' not in c for c in commands if c[0] == 'compose' and 'run' in c)
    assert any('--entrypoint' in c and 'nginx' in c and '-t' in c for c in commands)
    assert run().returncode == 0
    assert calls() == commands


def test_malformed_manifest_never_stops_services(deployment):
    state, run, calls = deployment
    assert run(MANIFEST='LOCALLOOP_CORE_IMAGE=untrusted:latest\n').returncode != 0
    assert not any('stop' in c for c in calls())
    assert not (state / 'maintenance').exists()


def test_failed_first_migration_preserves_backup_and_requires_review(deployment):
    state, run, calls = deployment
    assert run(FAIL_MIGRATION='1').returncode != 0
    assert (state / f'failed-{TAG}').exists()
    assert (state / 'maintenance').exists()
    assert not (state / 'current').exists()
    assert list((state / 'backups').glob('*.sqlite3'))
    commands = calls()
    assert not any('up' in c and '--help' not in c for c in commands)
    assert run().returncode == 0
    assert calls() == commands


def test_failed_update_restarts_only_compatible_previous_release(deployment):
    state, run, calls = deployment
    previous = state / 'releases' / PREVIOUS
    previous.mkdir(parents=True)
    (previous / 'images.env').write_text(''.join(
        f'LOCALLOOP_{name.upper()}_IMAGE=ghcr.io/aucloire/localloop-{name}@sha256:{"b" * 64}\n'
        for name in ('core', 'integration', 'gateway')
    ))
    (state / 'current').write_text(PREVIOUS)
    assert run(FAIL_MIGRATION='1').returncode != 0
    assert (state / 'current').read_text() == PREVIOUS
    assert not (state / 'maintenance').exists()
    commands = calls()
    check = next(i for i, c in enumerate(commands) if '--check' in c and str(previous / 'images.env') in c)
    restart = next(i for i, c in enumerate(commands) if 'up' in c and str(previous / 'images.env') in c)
    assert check < restart


@pytest.mark.parametrize('failure', ['MISSING_WAIT_TIMEOUT', 'MISSING_IMAGE'])
def test_preflight_failure_does_not_pause_production(deployment, failure):
    state, run, calls = deployment
    assert run(**{failure: '1'}).returncode != 0
    assert not any('stop' in c for c in calls())
    assert not (state / 'maintenance').exists()
    assert not list((state / 'backups').glob('*.sqlite3'))
