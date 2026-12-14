# Hostinger VPS + Coolify Deployment Runbook

This runbook deploys the application with a new, empty PostgreSQL database.
It does not migrate local development data. The application image does not run
Alembic or `seed_admin` during startup.

## 1. Prepare the Hostinger VPS

1. Create a VPS with Ubuntu 24.04 LTS and record its public IPv4 address.
2. Connect using the SSH account supplied by Hostinger. Apply OS updates:

   ```bash
   sudo apt update
   sudo apt full-upgrade -y
   sudo apt install -y ca-certificates curl git
   ```

3. If enabling UFW, allow the actual SSH port before enabling the firewall, then
   allow HTTP and HTTPS:

   ```bash
   sudo ufw allow OpenSSH
   sudo ufw allow 80/tcp
   sudo ufw allow 443/tcp
   sudo ufw enable
   sudo ufw status
   ```

   Do not open PostgreSQL port 5432 to the public internet.
4. Install Coolify using the current instructions at
   [Coolify Installation](https://coolify.io/docs/installation). Use the
   installation command published by Coolify for the selected release; do not
   copy an old installer command from an unrelated guide. Coolify manages the
   Docker prerequisites and reverse proxy.

## 2. DNS and Coolify 4.7.10 project

1. In the domain DNS control panel, create an `A` record for the chosen hostname
   pointing to the VPS IPv4 address. If using `www`, create the corresponding
   `CNAME` or `A` record as appropriate for the DNS provider.
2. In Coolify, create a Project and Production Environment.
3. Add a Git repository resource and select Docker Compose:
   - Repository: `ebraamemad/Restaurant_Website_1`.
   - Branch: `v2-development`.
   - Build strategy: `Compose`.
   - Base Directory: repository root (`/`).
   - Docker Compose Location: `compose.yaml`.
   - Add the public domain to service `web` with target port `8000`.
4. Keep this Compose project/resource identity stable. The named volumes
   `postgres_data` and `restaurant_uploads` are persistent, but Compose scopes
   their actual Docker volume names to the project. Changing the project name
   can point the deployment at new, empty volumes.

Coolify's Docker Compose resource reads Compose variable references and exposes
required `${NAME:?message}` values as required environment entries; `${NAME:-x}`
values have defaults. After loading or reloading the Compose definition, review
the resource's Environment Variables and ensure all required entries below are
present. Do not upload `.env.example` as production secrets. See Coolify's
[Docker Compose guide](https://coolify.io/docs/applications/builds/docker-compose)
and [Environment Variables guide](https://coolify.io/docs/applications/configuration/environment-variables).

## 3. Coolify environment variables

Set these in the resource's Environment Variables. Do not commit production
values to Git or put them in the image.

| Variable | Required in Coolify? | Value / purpose |
|---|---:|---|
| `POSTGRES_DB` | Yes | New database name, for example `restaurant`. PostgreSQL's container entrypoint creates it when its data volume is empty. |
| `POSTGRES_USER` | Yes | New PostgreSQL role name. |
| `POSTGRES_PASSWORD` | Yes | Strong, unique password. Use URL-safe characters (hexadecimal is suitable), because Compose embeds it into `DATABASE_URL`. Placeholder values containing `replace-with` are rejected by the production app and migration service. |
| `APP_SECRET_KEY` | Yes | At least 32 random bytes encoded as hex. Generate with `python -c "import secrets; print(secrets.token_hex(32))"` on a trusted machine. |
| `ADMIN_USERNAME` | Yes | Initial administrator username passed to `seed_admin`. |
| `ADMIN_PASSWORD` | Yes | Initial administrator password; production rejects the default and requires at least 8 characters. Use a longer generated password. |
| `TRUSTED_HOSTS` | Yes | Keep the existing public hostname(s), comma-separated, e.g. `shop.example.com,www.shop.example.com`. Compose appends `189-105-38-153.sslip.io`; do not include scheme, path, port, or `*`. Add other domains here without removing existing values. |
| `FORWARDED_ALLOW_IPS` | Yes | Exact proxy source IP or narrow CIDR on the Docker network shared with `web`. Determine it on this VPS as described below; never guess and never use `*`. |
| `APP_NAME` | No | Display name used by application settings; Compose default is `Restaurant`. |
| `COOKIE_SAMESITE` | No | Cookie SameSite policy; default is `lax`. |
| `LOG_LEVEL` | No | Logging level; default is `INFO`. |
| `LOG_FORMAT` | No | Default is `json` for production logs. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Admin access-token lifetime; default is `1440` minutes. |
| `ADMIN_LOGIN_MAX_ATTEMPTS` | No | Per username/IP failed-login threshold; default `5`. |
| `ADMIN_LOGIN_MAX_ATTEMPTS_PER_IP` | No | Failed-login threshold per IP; default `20`. |
| `ADMIN_LOGIN_WINDOW_MINUTES` | No | Login-failure window; default `15`. |
| `ADMIN_LOGIN_MAX_ROWS_PER_KEY` | No | Login-attempt cleanup bound; default `50`. |
| `RATE_LIMIT_MAX_REQUESTS` | No | Per-route in-memory production request limit; default `200` per fixed window. |
| `VAPID_SUBJECT` | No | Web Push contact URI, preferably `mailto:you@example.com`; default `mailto:owner@example.com`. |
| `VAPID_PRIVATE_KEY` | No | Secret Web Push VAPID private key. Leave blank to disable Web Push. Store only in Coolify. |
| `VAPID_PUBLIC_KEY` | No | Matching Web Push public key. Leave blank when Push is disabled. |
| `PUSH_SEND_TIMEOUT_SECONDS` | No | Push request timeout; default `10`. |
| `PUSH_ALLOWED_ENDPOINT_HOSTS` | No | Push provider hostname allowlist; Compose supplies the application's default allowlist. Change only when the actual provider requires it. |

Compose sets `APP_ENV=production`, `COOKIE_SECURE=true`, and
`ALLOW_INSECURE_COOKIES_IN_PRODUCTION=false`; do not override these for the
public deployment. It listens internally on `8000`; `WEB_PORT` is not read by
Compose or the application and should not be configured. In `.env.example`,
`APP_ENV=development` and `COOKIE_SECURE=false` are local-development values
only. Compose builds the application's `DATABASE_URL` internally as:

```text
postgresql+psycopg://<POSTGRES_USER>:<POSTGRES_PASSWORD>@db:5432/<POSTGRES_DB>
```

Thus `db` is the Compose service hostname and `5432` is PostgreSQL's internal
port. Do not set `DATABASE_URL` separately in Coolify for this Compose file.
The app's `Settings` requires it, and Compose injects the constructed value into
both `web` and the one-off `migrate` service.

`DATABASE_URL` in `.env.example` is only for direct local development.
`TEST_DATABASE_URL` is test-only; never set it in Coolify. The code has no
SMTP/email settings or CORS configuration; no such values need to be supplied.

### Set `FORWARDED_ALLOW_IPS` without trusting arbitrary senders

Uvicorn reads `FORWARDED_ALLOW_IPS` directly. Its parser supports exact IPs and
CIDR networks. Do not use `*`, the VPS public IP, or an assumed Docker subnet:
the trusted value must be the source address from which Coolify's reverse proxy
actually connects to `web`.

After Coolify creates the resource/network, SSH to the VPS and inspect the
running containers and their attached networks:

```bash
docker ps --format 'table {{.Names}}\t{{.Networks}}'
docker inspect --format '{{range $name,$net := .NetworkSettings.Networks}}{{printf "%s %s\n" $name $net.IPAddress}}{{end}}' <proxy-container>
docker inspect --format '{{range $name,$net := .NetworkSettings.Networks}}{{printf "%s %s\n" $name $net.IPAddress}}{{end}}' <web-container>
```

Identify the proxy's address on the same network that it uses to reach `web`.
Prefer that single IPv4 address with `/32` (or IPv6 `/128`) in Coolify's
`FORWARDED_ALLOW_IPS`. If the proxy address changes after a proxy recreation,
inspect and update the value before relying on forwarded client IPs again.
Never widen to an entire network unless its membership is controlled and every
member is trusted to set forwarded headers. The project has no known public
domain or running Coolify network to inspect locally, so the actual values
cannot be prefilled here. If the proxy IP cannot be determined until the first
resource starts, use `127.0.0.1` temporarily (this trusts no external proxy),
keep the public domain unattached, inspect both containers, replace it with the
verified proxy address, and redeploy before opening the site.

## 4. Build and initialize a new empty database

The Compose stack contains:

- `db`: PostgreSQL 17 with persistent volume
  `postgres_data:/var/lib/postgresql/data`; it has no published host port.
- `uploads_permissions`: one-shot volume ownership setup for UID/GID `10001`.
  This helper runs as root only to set volume ownership; the application itself
  runs as the non-root `app` user.
- `web`: FastAPI served by one Uvicorn process on `0.0.0.0:8000`. Compose uses
  `expose`, not `ports`, so the service is available to Coolify's internal
  proxy, not directly on the VPS public interface.
- `migrate`: a separate one-shot service. `web` depends on it completing
  successfully, and it has `restart: "no"` so it is not a permanent worker.
  Compose's normal deployment order runs this job before starting `web`.

The application does not run Alembic at startup. `/ready` returns 503 when
PostgreSQL is unavailable, the `alembic_version` table does not exist, or the
database revisions do not exactly match the image's Alembic head. The existing
Compose healthcheck uses `/ready`, so web does not report healthy before
migrations complete.

This project does not require Coolify's generic pre-deployment command. Leave
that field empty: Compose itself runs the `migrate` dependency and does not
start `web` unless it exits successfully. Do not add a second migration hook,
which could race or execute twice. For an explicit staged migration before
starting web, run the separate Compose service as below.

For the first deployment, build the images, start only PostgreSQL and the
uploads volume preparation, run the migration job, seed the administrator,
then start `web`:

```bash
docker compose up -d db uploads_permissions
docker compose up --build migrate
docker compose run --rm --no-deps web python -m app.seed_admin
docker compose up -d web
```

Use the Compose project working directory and the same Coolify environment for
each command; do not run them from an unrelated clone or with different
credentials. This keeps PostgreSQL's `db` service DNS and the persistent
volumes consistent. A normal full Compose deployment also enforces this
ordering: if `migrate` exits unsuccessfully, `web` is not started and the
deployment must be treated as failed. Add the public domain only after the
initial migration, admin setup, and `/ready` check succeed.

`migrate` runs `python -m alembic upgrade head`. The online Alembic environment
obtains a PostgreSQL advisory lock, so concurrent migration commands from this
project serialize. Do not start a second release/migration process manually.
Check the result and the single repository head:

```bash
docker compose run --rm --no-deps migrate python -m alembic current
docker compose run --rm --no-deps migrate python -m alembic heads
```

The repository currently has one Alembic head, `e9f3b7a1c2d4`. `upgrade head`
is safe to repeat once the database is already at head; Alembic reports no
pending operations. Schema creation is by migrations only; the app does not
call `Base.metadata.create_all()`.

After migration and seeding, start and verify the service:

```bash
docker compose up -d web
docker compose ps
docker compose logs --tail=100 web db
```

Use Coolify's server-side Compose terminal/operations for the same sequence if
available. Otherwise, SSH to the VPS and run it from Coolify's actual Compose
project directory with the resource's resolved variables; do not copy the
Compose file to an unrelated project. For regular Coolify redeploys, Compose
runs the migration dependency before recreating `web`; the Uvicorn command
itself never runs Alembic. Do not attach the public domain while `/ready` is
unhealthy. `/health` is liveness only and does not check PostgreSQL or migration
state.

`seed_admin` checks for the configured username and only inserts it when
missing. Running it again does not update an existing password. There is no
password-change route or CLI in the repository. To change it safely, use the
Coolify terminal for the `web` container and enter this Python script; it
prompts for the password rather than placing it in shell history or process
arguments:

```bash
python - <<'PY'
from getpass import getpass
from sqlalchemy import select
from app.database import SessionLocal
from app.models import Admin
from app.security import hash_password

username = input("Admin username: ")
password = getpass("New password: ")
confirmation = getpass("Confirm new password: ")
if len(password) < 12 or password != confirmation:
    raise SystemExit("Password must be at least 12 characters and both entries must match.")

with SessionLocal() as db:
    admin = db.scalar(select(Admin).where(Admin.username == username))
    if admin is None:
        raise SystemExit("Admin username was not found.")
    admin.password_hash = hash_password(password)
    db.commit()
print("Admin password updated.")
PY
```

## 5. Domain, HTTPS, and forwarded headers

1. In Coolify, add the domain to the `web` service and set its internal target
   port to `8000`. Do not publish a `ports:` mapping for `web` or `db`.
2. Point DNS to the VPS and wait for DNS propagation.
3. Use Coolify's integrated reverse proxy/TLS handling and verify the
   certificate. Keep `COOKIE_SECURE=true`; admin cookies are secure-only.
4. Configure `TRUSTED_HOSTS` in Coolify with all existing/customer hostnames;
   Compose appends `189-105-38-153.sslip.io` without replacing that list.
   `app/main.py` additionally permits `localhost` and `127.0.0.1` for
   container-local checks. Do not set `*`.
5. Set `FORWARDED_ALLOW_IPS` to the actual Coolify proxy source/network.
   Uvicorn's proxy middleware uses it to accept `X-Forwarded-For` and
   `X-Forwarded-Proto`; trusting the wrong source can break client-IP rate
   limiting or trust spoofed headers. The application and API are same-origin,
   so do not add an open CORS policy.

## 6. Persistent data and backups

Do not use `docker compose down -v`, delete Coolify volumes, or change the
Compose project identity unless intentionally discarding the database and
uploads. A container/image recreation preserves the named volumes. The
PostgreSQL volume itself is not a backup.

For a consistent database-and-upload backup, schedule a short maintenance
window and stop application writes:

```bash
mkdir -p backups
chmod 700 backups
BACKUP_STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
docker compose stop web
docker compose exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "backups/restaurant-${BACKUP_STAMP}.dump"
docker compose run --rm --no-deps uploads_permissions python -c 'import pathlib,sys,tarfile; root=pathlib.Path("/app/app/uploads"); archive=tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz"); [archive.add(path, arcname=path.name) for path in root.iterdir()]; archive.close()' > "backups/uploads-${BACKUP_STAMP}.tar.gz"
sha256sum backups/*
docker compose start web
```

Run these commands from the Compose project directory on the VPS. The shell
redirections save the files on the VPS host, outside the containers and named
volumes. The helper container mounts the same uploads volume, so it can archive
files while the web process is stopped. Transfer both archives and their
checksums to storage **outside the VPS** (for example, an encrypted
administrator workstation or managed object storage):

```bash
scp backups/restaurant-YYYYMMDDTHHMMSSZ.dump backups/uploads-YYYYMMDDTHHMMSSZ.tar.gz user@BACKUP_HOST:/secure/restaurant/
```

Replace the example filenames, account, and backup host with the actual values.
Do not store the only copy on the VPS. Periodically verify the database archive
with `pg_restore --list` and test both restores on a separate, disposable
environment.

### Restore

1. Put the verified database and uploads archives on the VPS and compare their
   checksums.
2. Stop `web` and confirm the exact PostgreSQL target before restoring.
3. Prefer a new, separate recovery database, leaving the current database
   untouched. Choose a unique database name, create it inside the private
   PostgreSQL service, and restore into that empty database:

   ```bash
   docker compose exec db sh -c 'createdb -U "$POSTGRES_USER" restaurant_recovery'
   docker compose exec -T db sh -c 'pg_restore --exit-on-error --no-owner --no-acl -U "$POSTGRES_USER" -d restaurant_recovery' < backups/restaurant-YYYYMMDDTHHMMSSZ.dump
   ```

   Replace `restaurant_recovery` with a unique, approved name. This restore
   expects that database to be empty. Validate its revision and data before
   changing Coolify's `POSTGRES_DB` to the recovery name and redeploying the app;
   the existing PostgreSQL volume is retained, and the original database remains
   available for investigation. Do not use `pg_restore --clean` without an
   approved target and a backup of its current contents.
4. Restore the uploads archive into the persistent volume using the root-only
   helper service, while `web` remains stopped:

   ```bash
   docker compose run --rm --no-deps -T -i uploads_permissions python -c 'import os,pathlib,sys,tarfile; root=pathlib.Path("/app/app/uploads"); root.mkdir(parents=True,exist_ok=True); archive=tarfile.open(fileobj=sys.stdin.buffer,mode="r|gz"); archive.extractall(root,filter="data"); archive.close(); [os.chown(path,10001,10001) for path in root.rglob("*")]; os.chown(root,10001,10001)' < backups/uploads-YYYYMMDDTHHMMSSZ.tar.gz
   ```

5. Verify the database revision, sample rows, and uploaded files before starting
   `web`. Start the service and check `/ready`, `/`, and representative image
   URLs.

Database and uploads backups should be from the same maintenance window so
product image references and file contents remain consistent.

## 7. Updates and rollback

For each application update:

1. Review the release diff and pending Alembic migration source. Check whether
   it is backward-compatible and whether it drops data; take and verify an
   off-VPS backup before proceeding.
2. Build the new image, stop `web` for a single-instance maintenance window,
   then run the one-shot migration service before starting the new `web`:

   ```bash
   docker compose build web migrate
   docker compose stop web
   docker compose up migrate
   docker compose up -d web
   docker compose ps
   docker compose logs --tail=100 migrate web
   ```

3. Confirm `/ready` returns `{"status":"ready"}` and test login, products,
   ordering, and image uploads. Do not run deployment and migration commands
   concurrently.
4. If the new app fails but the old schema is compatible, redeploy the previous
   image. Do not assume every migration can be downgraded: some historical
   migrations remove data and their downgrade is not a data restore.
5. If the schema is not compatible or data was changed/lost, stop writes and
   restore both matching pre-update backups to a verified recovery target.
   Keep the failed release and logs for investigation; do not delete volumes.

## 8. Go-live verification

- `docker compose ps` shows PostgreSQL healthy and `web` healthy.
- `https://<domain>/health` returns HTTP 200.
- `https://<domain>/ready` returns HTTP 200 only after the database is at the
  current Alembic head.
- The home page, `/admin/login`, product pages, `/api/products`,
  `/api/categories`, `/manifest.json`, `/sw.js`, and static icons load over
  HTTPS.
- Log in using the initial Admin account, then change its password using the
  secure procedure above.
- Upload a test product image, confirm its `/uploads/...` URL works, restart
  `web`, and confirm both the image and database record remain.
- Confirm no public listener exposes PostgreSQL or port 8000 directly; Coolify
  should route the public domain to `web:8000`.
- Confirm an off-VPS database-and-uploads backup exists and its restore has
  been tested outside production.

## Scope and unverified items

This repository configuration has not been deployed to Hostinger. A Docker
image build, `docker compose config`, Coolify UI configuration, DNS, TLS
issuance, and VPS backup/restore were not executable/verified in the local
development environment. Validate these in a non-production staging resource
before opening the production domain.
