# Fly review machine

The desired runtime lives in [`runtime.env`](runtime.env): Herdr **0.9.3**, Pi
**1.4.0**, and Herdcats Bridge **0.5.0**, with pinned publisher SHA-256 digests
for Linux amd64 and arm64.

## Update the existing review machine

From the repository root, after signing in with `fly auth login`:

```sh
sh ios/review-fly/deploy.sh herdrcat-review-d4f11a11
```

This builds the image and deploys to the named app using `fly.toml.example`.
The app must already have its `review_data` volume and `REVIEW_SSH_PASSWORD`
secret. For a new app, first provision these using the example Fly configuration.
The deploy script disables spare-machine creation for this single-machine setup.

The machine stops when there are no active connections and starts automatically
on the next SSH connection. No machines are kept running while idle. Files on
the volume persist, but running terminal processes end when the machine stops.

**Deployment restarts the machine and interrupts its active terminals.** Finish
important work first. The volume preserves files, credentials, settings, and Pi
history; it does not preserve running processes. Plain `pi` launches the declared
version. Open a Pi pane in Terminal. Do not resume the same session concurrently
in a second process.

## What is managed

- Image build downloads and verifies all runtime artifacts against `runtime.env`,
  then checks the Pi, Herdr and Bridge versions and the Bridge protocol.
- The image keeps its bundle at `/opt/review`, outside the mounted `/data` volume.
- Before starting SSH or Herdr, startup runs as `review` to reconcile only
  `~/.local/bin/herdcats-bridge`. Startup does not install, update, or remove Pi
  extensions.
- Pi settings are seeded from `pi-settings.json` only when settings do not exist.
  Existing credentials, settings, history, project files and other extensions
  remain untouched. No recursive ownership changes are made.
- Startup verifies that the home copies match the image. A mismatch or missing
  runtime stops startup with a clear error. It does not download at boot.

Check a deployed machine without opening transcripts:

```sh
fly ssh console --app herdrcat-review-d4f11a11 --user review \
  -C 'review-verify /data/home/review'
```

That command checks installed files and versions without reading session data.

## Development checks

```sh
python3 -m unittest discover -s ios/review-fly/tests -v
docker build --platform linux/amd64 -t herdcats-review:test ios/review-fly
python3 ios/review-fly/tests/smoke_runtime.py herdcats-review:test
```

The smoke check uses a disposable local container and volume. It checks startup,
Bridge reconciliation on restart, and preservation of synthetic Pi user files.
It makes no provider requests and uses no real credentials.

When upgrading, change the manifest's versions and corresponding release digests
together, run the checks, then deploy. Rebuilding and redeploying the previous
revision rolls back the managed runtime. Back up important user data before
testing session-history compatibility across Pi upgrades; runtime rollback does
not undo any data migration performed by an agent.
