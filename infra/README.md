# LocalLoop deployment and operations

The existing production topology uses a dedicated `localloop` Compose project, the external `localloop_sqlite-data` volume and native Cloudflare Tunnel. Core and context integration run as independent non-root containers with one worker each. Docker gateway binds `127.0.0.1:8765`; host Nginx and native cloudflared are managed by the STB operator. `/api/context/` routes to integration; other paths route to Core. Integration reaches Core over `http://core:8765` and partners over HTTPS. The integration service can also run on a separate host.

| Service | Memory limit | CPU limit |
| --- | --- | --- |
| Core | 256 MiB | 0.50 |
| Integration | 192 MiB | 0.50 |
| Gateway | 64 MiB | 0.25 |

Limits are configuration, not measured resource consumption. Monitor available memory and competing workloads. Host Nginx and cloudflared are outside these limits. Docker storage is on the external mount `/mnt/stb-storage`. Do not use the optional Compose `public` profile on the existing STB; its native tunnel is already managed separately.

## Local verification

From the repository root in PowerShell with Docker Engine/Desktop and Compose, copy `.env.example` to `.env` if absent, set a private valid JWT secret and optional provider credentials. Use a separate project and available port 8765, not the production volume.

```powershell
docker compose -p localloop-infra-test --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml config --quiet
docker compose -p localloop-infra-test --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml up -d --build --wait --wait-timeout 120 core integration gateway
Invoke-RestMethod http://127.0.0.1:8765/api/health
Invoke-RestMethod http://127.0.0.1:8765/api/context/health
docker compose -p localloop-infra-test --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml down
```

Both health endpoints should return `{"status":"ok"}`; they do not establish live upstream authorization. `compose.phone.yaml` binds the gateway to all host interfaces for trusted-LAN phone testing. Use it instead of `compose.local.yaml` only when needed, restrict firewall access, and stop it afterward. Never use `compose.stb.yaml` for an isolated test: it targets the existing production volume.

## Container releases

[Container release workflow](../.github/workflows/container-release.yml) runs backend/integration and Expo CI against main, builds AMD64/ARM64 images, smoke-tests through an isolated gateway and publishes `deploy-<commit SHA>` GitHub releases with immutable image digests and matching Compose assets. A superseded main revision is not promoted. Do not edit release assets or use floating production image tags. Protect main and review workflow and infrastructure changes; a trusted release is consumed by the operator's root service.

GHCR packages must be accessible to the STB Docker daemon. For private packages, authenticate as the operating account using a read-only `read:packages` credential. Never embed registry, JWT, provider or tunnel secrets in release assets. APK builds are separate from container CI. Even documentation-only merges currently trigger the main-branch release workflow; monitor its result rather than assuming no deployment occurs.

## Initial STB installation

Operator-only procedure. The paths below match the existing setup; verify the external mount, Docker storage and volume before installing. Retain the existing `.env`, JWT secret, database volume, and host tunnel configuration. The private `.env` must contain server credentials; inbound partner keys and outbound provider keys are distinct. Set permissions to 600; never print the environment or resolved Compose config in shared logs.

After a successful deployment release exists, from the STB checkout:

```bash
cd /mnt/stb-storage/localloop
git status --short
git pull --ff-only origin main
mountpoint /mnt/stb-storage
docker info --format '{{.DockerRootDir}}'
docker volume inspect localloop_sqlite-data --format '{{.Name}}'
chmod 600 .env
sudo install -m 0755 infra/deploy.sh /usr/local/sbin/localloop-deploy
sudo install -m 0644 infra/localloop-deploy.service infra/localloop-deploy.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start localloop-deploy.service
sudo journalctl -u localloop-deploy.service -n 80 --no-pager
```

The updater checks resources, mount and architecture, pulls and verifies immutable images, stops the affected services, backs up and migrates SQLite, and checks both local health endpoints. It uses the existing named volume and a deployment lock. It avoids `docker compose run --pull` for older Compose versions. Failed/interrupted deployments are recorded; a previous release is restarted only if compatible with the current schema. No automatic destructive restore is attempted. Never remove the production volume or run `docker compose down -v` on it.

Verify local and public endpoints before enabling periodic updates:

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

## Operations and recovery

The timer checks for a new release approximately every three minutes after the preceding check completes. Ordinary application changes require a successful merged release; the updater/systemd units themselves require explicit operator installation. Do not rerun initial installation on every release.

```bash
sudo journalctl -u localloop-deploy.service -n 100 --no-pager
cat /mnt/stb-storage/localloop-deploy/current
systemctl list-timers localloop-deploy.timer
docker ps --filter label=com.docker.compose.project=localloop
docker inspect --format '{{.Name}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}' localloop-core-1 localloop-integration-1 localloop-gateway-1
```

State is stored under `/mnt/stb-storage/localloop-deploy`, including `current`, `releases/`, `backups/`, `deploy.lock`, and maintenance/failure markers. A manual offline maintenance operation must acquire the same lock and coordinate the maintenance marker. Do not delete the lock file. Disable the timer only when an operator needs to suspend automated updates (`sudo systemctl disable --now localloop-deploy.timer`); enable it again after verified recovery.

### Backups and data changes

The SQLite snapshot produced by the updater is a verified database backup, not a complete poster-media backup. The database and poster directory are in the persistent volume at `/var/lib/localloop/localloop.sqlite3` and `/var/lib/localloop/event-posters` by default. For full recovery retain both. Use the SQLite backup API rather than copying a live database file; coordinate media snapshots with stopped writers. Copy verified backups to another authorized device and retain previous compatible images. Backups contain private data.

For local online database snapshots, `infra/backup.sh` uses SQLite's backup API and verifies integrity; it assumes the default Compose project and `.env`. It does not archive media. For the STB use the deployed release configuration and verified operator backup procedure, not a different local project. The optional [demo seeder](../backend/README.md#demonstration-data) requires an explicit offline operation for production; it must never run automatically during deployment.

If a failure occurs, inspect the journal, available resources, current release, maintenance marker and backups before retrying. Do not restart old images against an incompatible schema. The first deployment has no previous release to restore. A database restore after new writes can lose those writes and is a separate data-recovery decision. Never delete the volume or blindly clear maintenance markers. After correcting the issue and verifying data/service state, an operator can clear the relevant failure/maintenance marker and start the deployment service or publish a corrected release. Recheck health and timer state afterward.
