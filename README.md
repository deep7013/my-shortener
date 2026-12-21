# My Shortener

Create short links with optional custom aliases and expiration dates. Copy a link, download its QR code, or sign in to manage links and review clicks on your dashboard.

The app runs on Flask and SQLAlchemy. Local development uses SQLite by default. The [Render Blueprint](render.yaml) runs Gunicorn with a PostgreSQL database supplied by Neon. Password recovery uses Brevo's HTTPS email API.

## Preview and engineering guides

![My Shortener homepage](docs/demo/home-1280.png)

[Mobile screenshot](docs/demo/home-390.png) · [Offline sample](docs/demo/index.html)

Download the sample HTML and open it locally, or run `make demo` and visit http://127.0.0.1:5517. It uses reserved example addresses and creates no public redirects. Rebuild it with `python scripts/build_demo.py` after homepage changes.

| Guide | What it covers |
| --- | --- |
| [High-level design](docs/HLD.md) | Services, trust boundaries and failure modes |
| [Low-level design](docs/LLD.md) | Modules, API contracts and request sequences |
| [Database design](docs/DATABASE.md) | Entity relationships, constraints and schema changes |
| [Operations](docs/OPERATIONS.md) | Testing, security and rollback |
| [Deployment](docs/DEPLOY.md) | Free hosting prerequisites and environment setup |

Application code lives under `shortener/`. Use `tests/` for regression checks, `database/` for SQL, and `scripts/` for development utilities. Historical scripts under `scripts/legacy/` are reference material only.

## Run locally

Use Python 3.12 and Git. In a macOS or Linux terminal, run these commands.

```sh
git clone --branch ui-deploy https://github.com/deep7013/my-shortener.git
cd my-shortener
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python app.py
```

Open [localhost on port 5000](http://127.0.0.1:5000/). Leave DATABASE_URL unset to use a local database in instance/shortener.db. Generating a new secret invalidates previous sign-in cookies.

### Try the API

With the server running, open another terminal.

```sh
curl -X POST http://127.0.0.1:5000/api/shorten \
  -H 'Content-Type: application/json' \
  -d '{"long_url":"https://example.org/guide","vanity":"guide","expires_days":7}'
```

Open the returned `short_url` to test the redirect. Visit `/qr/guide` to download its PNG. Omit `vanity` to generate a new alias automatically. Omit `expires_days` for a link without a scheduled expiry.

## Deploy using free plans

Use free accounts without a payment method. Stop if a provider requires a paid plan, billing details or a trial. Keep all keys, passwords and connection strings out of Git, screenshots and chat.

### 1. Select the Neon database

1. Open the [Neon console](https://console.neon.tech/), select your organization and project, then open **Branches**.
2. Check the intended database branch and its expiration settings. Use a dedicated database. Startup creates missing tables and does not migrate existing tables.
3. Click **Connect**, select that branch, database and role, and enable connection pooling. Keep the SSL settings in the connection string. Copy it directly into Render's secret field when prompted.

The Neon branch selects the data. The GitHub branch `ui-deploy` selects the application code. Connecting Neon to ChatGPT is optional for deployment and does not configure Render automatically.

### 2. Set up password recovery

1. Create a [Brevo](https://www.brevo.com/) Free account. Enter your name and project or organization name. Select **I don't have a website** if the site is still offline and you have no website.
2. In Settings, open **Senders** and verify an email address you control. Complete any required transactional email approval.
3. Under **SMTP & API → API Keys**, generate an API key. Save it privately. The app uses the HTTPS API.

### 3. Publish the Flask service

1. On the [Render dashboard](https://dashboard.render.com/), skip the initial service picker if needed. Choose **New → Blueprint**.
2. Connect GitHub and select `deep7013/my-shortener`. Choose branch `ui-deploy` and file `render.yaml`.
3. Confirm the proposal contains one **Free web service**. Supply these three values when prompted.

| Render variable | Value |
| --- | --- |
| `DATABASE_URL` | Pooled PostgreSQL connection string for your Neon branch |
| `BREVO_API_KEY` | Brevo HTTPS API key |
| `BREVO_SENDER_EMAIL` | Exact verified sender address |

The Blueprint generates `SECRET_KEY` and enables secure cookies. Keep that key stable across deploys. Apply the Blueprint and open the assigned HTTPS address when Render reports **Live**.

### 4. Verify the deployment

- Create a short link and open it in a private browser window. Test it again after a service restart to confirm persistence.
- Register with an inbox you control. Choose **Login → Forgot password?** and request a code. Enter the six-digit code and a new password within ten minutes. Confirm the new password works.
- Each reset requires a fresh email code. Five incorrect attempts invalidate it. A successful reset consumes it. If no message arrives, check spam, Brevo transactional logs, sender approval and the Render environment variables.

Render Free can sleep after 15 idle minutes, delaying the next redirect. Quotas can interrupt service. In-memory request limits reset on restart. Review [deployment notes](docs/DEPLOY.md) for abuse prevention, backups and click data retention before public promotion.

## Run checks

With the virtual environment active, run `python -m tests.check_shortener`. The checks use disposable SQLite storage and simulated email delivery. They cover redirects, QR generation, guest link ownership and password resets. Test the real Neon and Brevo connections separately after deployment.
