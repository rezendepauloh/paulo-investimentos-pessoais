🌐 **Language / Idioma:** **English** | [Português (PT-BR)](instalacao_e_deploy_docker.pt-BR.md)

# Installation & Docker Compose Deployment Guide

<!-- doc-ref: 00-iniciar.sh::start_system -->
<!-- doc-ref: 00-iniciar.sh::rodar_testes -->
<!-- doc-ref: .github/workflows/deploy.yml -->

> **Objective:** Step-by-step instructions for running the development environment (WSL/Linux) and production environment (Homelab Server / Dockge / UmbrelOS).

---

## 1. Prerequisites & Local Hardening

- **Docker Engine & Docker Compose** (or Docker Desktop with WSL2 on Windows).
- `.env` configuration file populated from `.env.example` and protected with strict permissions:
  ```bash
  cp .env.example .env
  chmod 600 .env
  ```
- Configure mandatory authentication in **Fail-Closed** mode (`REQUIRE_AUTH=true`, `DASHBOARD_AUTH_PASSWORD_HASH`, `DASHBOARD_SESSION_SECRET`) and set `ALLOWED_HOSTS`.
- Place Google Cloud credentials (`credentials.json`) inside `data/` with `chmod 600`.
- The container runs as a non-privileged user (`appuser` UID `10001`), with `no-new-privileges:true`, `cap_drop: [ALL]`, and default binding restricted to `127.0.0.1` (`BIND_ADDRESS=127.0.0.1`).

---

## 2. Quick Start on WSL / Linux

To start the development container with ports and permissions configured:

```bash
chmod 755 00-iniciar.sh
./00-iniciar.sh
```

Or directly via Docker Compose:

```bash
docker compose up -d --build
```

The application will be available locally at: **`http://127.0.0.1:8502`** (or on the port defined in `PORT`).

> **Note on host permissions:** If older runs as `root` left `data/` or `logs/` owned by `root:root`, fix ownership on the host before starting the `appuser` (UID `10001`) container:
> ```bash
> sudo chown -R 10001:10001 data logs
> chmod 750 data logs
> chmod 600 data/credentials.json data/*.db
> ```

---

## 3. Useful Docker Commands

| Action | Command |
| :--- | :--- |
| **View Logs** | `docker compose logs -f` |
| **Stop Services** | `docker compose down` |
| **Restart Application** | `docker compose restart` |
| **Run Test Suite** | `./00-iniciar.sh --test` |
| **Open Container Shell** | `docker compose exec app bash` |

---

## 4. Production Server Deployment (Homelab / Dockge)

1. Ensure `.env` defines `HOMELAB_HOST`, `HOMELAB_USER`, `HOMELAB_DEST_DIR`, `REQUIRE_AUTH=true`, `DASHBOARD_AUTH_PASSWORD_HASH`, and `DASHBOARD_SESSION_SECRET` (the launcher aborts in **Fail-Closed** mode if any item is missing).
2. Run option `6` via `./00-iniciar.sh --deploy` to synchronize the code and recreate the container with the new build:
   ```bash
   ./00-iniciar.sh --deploy
   ```
3. Since `docker-compose.server.yml` binds to `127.0.0.1:${PORT:-8094}`, access securely via an **SSH tunnel** or a TLS Reverse Proxy:
   ```bash
   ssh -L 8094:127.0.0.1:8094 <HOMELAB_USER>@<HOMELAB_HOST>
   ```
4. If you prefer to synchronize manually on the remote server after `rsync`/`scp`:
   ```bash
   chmod 750 . data logs && chmod 600 .env data/credentials.json
   docker compose -f docker-compose.server.yml up -d --build --force-recreate app
   ```

---

## 5. Automated CI/CD Deployment (GitHub Actions + UmbrelOS)

The workflow [`.github/workflows/deploy.yml`](../../.github/workflows/deploy.yml) (`Deploy to Homelab (UmbrelOS)`) automates production deployment using the organization's self-hosted runner (`[self-hosted, homelab, umbrel]`):

- **Triggers:** Automatic on `push` to `main`, or manual via `workflow_dispatch`.
- **Concurrency:** Serialized under group `homelab-deploy-paulo-investimentos-pessoais` (`cancel-in-progress: false`) with a `15`-minute timeout.
- **File Synchronization:** Synchronizes the repository to `/home/umbrel/umbrelos-scripts/compose/paulo-investimentos-pessoais` using `rsync -a --delete` (with automatic `tar` fallback when `rsync` is unavailable), while preserving and excluding local runtime/state paths (`.git`, `.env`, `.env.*`, `data`, `logs`, `uploads`, `backups`, `certs`, `temp`, `scratch`, `web/vendor`, `__pycache__`, `.pytest_cache`, `.venv`, and `venv`).
- **Stack Rollout:** Exports `APP_VERSION` from `VERSION` when present, runs `docker compose -f docker-compose.server.yml up -d --build` (falling back to `compose.yaml` or default `docker compose`), and finishes with `ps` to confirm the container is up.
