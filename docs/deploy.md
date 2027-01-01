# Deploy — gravelines

The app runs on **gravelines**, provisioned by **server-setup**, which owns the foundation: base
packages including Postgres, nginx and certbot, ssh/ufw/tuning, PG backups, Alloy. This repo's
`ansible/` play only ships the app, consuming server-setup's `postgres_db` and `nginx_site` roles: a
hardened systemd unit running **single-worker** hypercorn behind an nginx/TLS vhost at
`rulings.krcg.org`.

**Deploy runs via CI (`Deploy` workflow, `workflow_dispatch` against the `production` environment)
or from a laptop.** CI's `Release` workflow only builds and attaches the release artifacts — see
[operations.md](operations.md). Ansible tooling comes from the repo-root project's `dev` group (the
`ansible:*` tasks in `mise.toml` run from `ansible/` and call `uv run --project ..`).

```shell
mise run ansible:ping          # ansible ping as the deploy user — run this first
mise run ansible:dry-deploy    # --check --diff; review before applying
mise run ansible:deploy        # deploy the latest GitHub Release
RELEASE_TAG=v0.9 mise run ansible:deploy   # pin a specific release
SOURCE=local mise run ansible:deploy       # build and deploy a local wheel (dev)
QUICK=1 mise run ansible:deploy            # artifacts only (--tags app): wheel + unit, skip db/nginx
```

If `mise run ansible:ping` fails on auth, the `deploy` user's key is not authorised on gravelines yet.

**A read-only `command` in a deploy role carries `check_mode: false`.** Ansible skips `command`
under `--check`, and a skipped one still registers `rc: 0` with an empty stdout — so a task that
reads a version and a task that acts on it either kill the dry run outright or make it report a
change that would never happen. Both have bitten this deploy: `nginx_site`'s nginx-version probe
(server-setup 1.0.7) and `asgi_service`'s venv-interpreter probe, which had `mise run ansible:dry-deploy`
announcing it would delete the live venv. Reading changes nothing; let it read.

**Wait for the release build before deploying.** `mise run release` only tags; the wheel and the
frontend dist are built by CI and attached to the GitHub Release afterwards, and `mise run ansible:deploy`
fetches those assets. Deploying in the gap installs an incomplete release and the site answers
**502** — nginx is up, nothing is listening on the backend port. Deploying again once the assets are
there fixes it; nothing needs to be undone. Check first:

```shell
gh run list --repo vtes-biased/rulings-website --limit 3   # the Release run must be `completed`
gh release view <tag> --repo vtes-biased/rulings-website   # and the assets must be attached
```

## One-time prerequisites

1. **DNS** — `rulings.krcg.org` → `152.228.170.51` (A record).
2. **The vault password**, decryptable with your SSH key (below).
3. **Secrets** — `vault.yml` filled and the GitHub App key dropped in (below).
4. **The archon OAuth client**, registered with its redirect URI verbatim (below). Nobody can log in
   without it.

## The vault password

The production ansible-vault password lives **in the repo, sops-encrypted**, in
`ansible/secrets/vault-pass.sops.yaml`, decryptable only by the admins whose SSH public keys
`ansible/.sops.yaml` lists as age recipients (`ssh-ed25519` or `ssh-rsa`). `ansible.cfg`'s
`vault_password_file` is `ansible/vault-pass.sh`, an executable ansible runs: it prints what
[`sops`](https://getsops.io) decrypts, so the password never sits on disk. Nothing to do before a
deploy, `mise run ansible:lint` or an `ansible-vault` command but have `sops` (pinned in the repo's `mise.toml`:
`mise install`) and point it at your private key when it is not `~/.ssh/id_ed25519` or
`~/.ssh/id_rsa`:

```shell
export SOPS_AGE_SSH_PRIVATE_KEY_FILE=~/.ssh/<your key>   # e.g. in your mise [env]
```

**Adding a recipient.** Add the PUBLIC key (e.g. a line of `https://github.com/<user>.keys`, without
its comment, checked with its owner: a hijacked account can swap the keys it serves, so the list is
pinned and reviewed, never refetched blindly) to the comma-separated `age` list of
`ansible/.sops.yaml`, then, as an existing recipient, re-key the file:

```shell
cd ansible && sops updatekeys secrets/vault-pass.sops.yaml secrets/api-token.sops.yaml
```

The password value is unchanged — you are only widening who can decrypt it. **Removing** a recipient
is the same flow with their key deleted, but re-keying only stops *future* decrypts: anyone who
already decrypted still holds the password. Revoking for cause means rotating the password itself:
`ansible-vault rekey` every vaulted file to a new one, then `sops edit secrets/vault-pass.sops.yaml`
to store it.

## Secrets — the GitHub App

The app pushes approved rulings to `vtes-biased/vtes-rulings` as a GitHub App. Two kinds:

**The private key (PEM)** — multi-line, kept vault-encrypted at
`ansible/roles/asgi_service/files/rulings_github_app.pem.vault`, decrypted by the `asgi_service` role
to `/etc/rulings/rulings_github_app.pem` on the host.

**The Client ID and Installation ID** — short scalars in `vault.yml`, edited with
`ansible-vault edit inventories/production/group_vars/all/vault.yml`. `vars.yml` shows how each is
wired into the app env:

```yaml
vault_db_password: "<the vtes-rulings db password>"
vault_session_secret_key: "<openssl rand -hex 32>"
vault_discord_webhook: "https://discord.com/api/webhooks/..."
vault_discord_bot_token: "<Discord bot token for reading proposal threads>"
vault_api_token: "<openssl rand -hex 32, mirrored in ansible/secrets/api-token.sops.yaml>"
vault_archon_client_secret: "<shown once at client registration>"
vault_rulings_github_client_id: "Iv23li..."          # the App's Client ID (JWT issuer)
vault_rulings_github_installation_id: "12345678"     # numeric
```

The bot API token also lives sops-encrypted in `ansible/secrets/api-token.sops.yaml` (same
recipients in `ansible/.sops.yaml` as the vault password) so `/propose` can decrypt it locally
(`sops decrypt --extract '["api_token"]' ansible/secrets/api-token.sops.yaml`) without SSHing to
gravelines. `API_TOKEN_USER_ID` is non-secret and sits in `vars.yml`.

The installation id is the number in `https://github.com/settings/installations/<ID>`, or
`gh api /repos/vtes-biased/vtes-rulings/installation --jq .id`.

The `krcg-static` rebuild dispatch uses the **same App through a separate installation** — see
[vtes-ecosystem.md](vtes-ecosystem.md). Reaching a repo on another account required making the App
public, which is irreversible once installed there.

## Secrets — the archon OAuth client

Login is OAuth2 against archon; there is no local password. **Two archon deployments, two clients** —
separate databases, so a registration on one is unknown to the other:

| | archon | env var | client id | client secret |
|---|---|---|---|---|
| **prod** | `archon.vekn.net` | `ARCHON_URL` in `vars.yml` | `app_env.ARCHON_CLIENT_ID` | `vault_archon_client_secret` |
| **dev** | `archon.krcg.org` (beta) | none — `archon.py` defaults to it | `.env` | `.env` |

Register each where it belongs (the CRUD is IC-or-DEV: `POST /oauth/clients`, or the Developer
section of the archon profile page), with:

- **Redirect URI** — archon matches it **verbatim**, no prefix match. Give each client only its own:
  `https://rulings.krcg.org/login/callback` for prod (derived from `SITE_URL_BASE`),
  `http://127.0.0.1:5000/login/callback` for dev (the `mise run serve` bind, and the `SITE_URL_BASE`
  default).
- **Scope** — `profile:read` only. `user:impersonate` would hand us the whole archon API and we need
  nothing from it.
- **Client ID** — public: it rides in every consent URL the browser sees, so it sits plaintext in
  `vars.yml` (prod) and `.env` (dev).
- **Client secret** — displayed **once**. For prod, have `ansible-vault edit` open *before* you
  register.

Archon's production nginx proxies `/oauth` as an allowlisted prefix, so the handshake works there.
