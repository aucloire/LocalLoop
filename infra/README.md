# LocalLoop STB deployment

The production configuration uses the existing `localloop` Compose project,
`localloop_sqlite-data` volume and native Cloudflare Tunnel. Core and integration
run as independent non-root containers with one worker each. The Docker gateway
binds only `127.0.0.1:8765`; host Nginx and native cloudflared are maintained by
the STB operator. `/api/context/` is routed to integration; all other paths go to
Core. The integration container reaches Core at `http://core:8765` and uses HTTPS
for external providers. The approved STB placement does not change the API.

| Service | Memory limit | CPU limit |
| --- | --- | --- |
| Core | 256 MiB | 0.50 |
| Integration | 192 MiB | 0.50 |
| Gateway | 64 MiB | 0.25 |

Limits are initial values, not measured peak consumption. Monitor other STB
workloads and keep sufficient available memory. Native cloudflared and host
Nginx are outside these limits. Do not enable the optional Compose `public`
profile on this machine. Docker uses the external mount `/mnt/stb-storage`.

## Local verification

From the repository root in PowerShell with a private `.env` containing a valid
JWT secret and optional provider keys, use a separate Compose project and free
port 8765. This creates a new local volume, not the production database.

```powershell
docker compose -p localloop-infra-test --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml config --quiet
docker compose -p localloop-infra-test --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml up -d --build --wait --wait-timeout 120 core integration gateway
Invoke-RestMethod http://127.0.0.1:8765/api/health
Invoke-RestMethod http://127.0.0.1:8765/api/context/health
docker compose -p localloop-infra-test --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml down
```

Both health endpoints should return `{"status":"ok"}`. These are service health
checks, not proof of upstream authorization. Never use the STB override for an
isolated test. It intentionally references the existing production volume.

## Container publishing

The Container release workflow runs both existing CI workflows against main,
builds AMD64 and ARM64 images on GitHub-hosted infrastructure, verifies the
images through an isolated gateway and publishes `deploy-<commit SHA>` GitHub
releases with exact image digests and the matching Compose configuration.
A superseded main revision is not promoted. Only deployment releases should
be marked latest. Do not edit or replace their assets. Protect main and require
review of workflow and infrastructure changes: a trusted release's Compose
configuration is applied by the STB operator's root service.

New GHCR packages can be private. Make the three LocalLoop packages public if
appropriate for this public repository, or authenticate Docker as root with a
read-only `read:packages` credential. Never put registry or provider credentials
in release assets. Do not use a floating tag as a production deployment input.

## Initial STB installation

The following paths match the existing STB setup. Confirm the mount, Docker
storage, project and volume before installation. Keep the original `.env`, JWT
secret, native tunnel configuration and database volume. Add outbound Aeriva,
CourtSlot and Geoapify keys to the private `.env`; inbound partner keys are
separate. The Core URL inside Compose is configured independently of the file's
local-development URL. Set file permissions to 600. Never print the file or the
resolved Compose environment to a shared log.

After the infrastructure PR is merged and a successful deployment release
exists, on the STB:

```bash
cd /mnt/stb-storage/localloop
git status --short
git pull --ff-only origin main
mountpoint /mnt/stb-storage
docker info --format '{{.DockerRootDir}}'
docker inspect --format '{{range .Mounts}}{{if eq .Destination "/var/lib/localloop"}}{{.Name}}{{end}}{{end}}' localloop-core-1
docker volume inspect localloop_sqlite-data --format '{{.Name}}'
chmod 600 .env
sudo install -m 0755 infra/deploy.sh /usr/local/sbin/localloop-deploy
sudo install -m 0644 infra/localloop-deploy.service infra/localloop-deploy.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start localloop-deploy.service
sudo journalctl -u localloop-deploy.service -n 80 --no-pager
```

The initial deployment is a maintenance operation: the gateway, integration
and Core are stopped before the verified SQLite backup and migration. Existing
containers must use the expected named volume. Never remove the volume or run
`docker compose down -v` on the STB. The script checks free space, available RAM,
architecture and mount, validates the required Compose command options, pulls
and verifies the immutable images before pausing traffic, and checks both
local endpoints after startup. A lock prevents overlapping deployments. A failed
or interrupted deployment is recorded on external storage. A previously active
release is restarted only if its Core accepts the current schema; the script
never automatically restores a database snapshot. The updater avoids the
`docker compose run --pull` option, which is absent on older Compose versions;
the one-off containers use already downloaded immutable images.

Verify the local and public endpoints before enabling periodic updates:

```bash
curl -fsS http://127.0.0.1:8765/api/health
curl -fsS http://127.0.0.1:8765/api/context/health
curl -fsS https://localloop.stei.fun/api/health
curl -fsS https://localloop.stei.fun/api/context/health
docker stats --no-stream
free -h
sudo systemctl enable --now localloop-deploy.timer
systemctl list-timers localloop-deploy.timer
```

Copy the verified snapshot in `/mnt/stb-storage/localloop-deploy/backups` to
another device. Backups contain private production data. Retain the previous
release images and verified snapshots until recovery is no longer needed;
review disk usage periodically. There is no automatic destructive cleanup.

## Operations and recovery

The timer checks the latest deployment release every three minutes after the
previous check completes. Ordinary backend and integration fixes need only a
successful PR merge and release. The Expo APK is built separately. Release
configuration and gateway images are updated together. Changes to the updater
itself or its systemd units require an explicit operator installation; the root
updater does not replace itself automatically.

```bash
sudo journalctl -u localloop-deploy.service -n 100 --no-pager
cat /mnt/stb-storage/localloop-deploy/current
docker inspect --format '{{.Name}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}' localloop-core-1 localloop-integration-1 localloop-gateway-1
sudo systemctl disable --now localloop-deploy.timer
```

If a failure occurs, inspect the journal, available resources, the maintenance
marker and the database backup before any retry. If the previous compatible
release was restarted, the failed revision will not be automatically retried.
Otherwise the stack may remain in maintenance; do not restart older images
against an incompatible schema. The first deployment has no recorded previous
release, so recovery from its failure is manual. An interrupted deployment
requires operator review even if the services happen to be healthy. A database
restore is a separate data-recovery decision: restoring a snapshot after new
writes have occurred can lose those writes. Never delete the production volume.
After resolving the issue and confirming the current data and service state,
an operator may remove the relevant `failed-deploy-<SHA>` and `maintenance`
markers and start the service again, or publish a corrected release. Enable the
timer only after verifying recovery.
