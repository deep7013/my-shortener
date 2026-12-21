# My Shortener

## Railway

1. Create a project from deep7013/my-shortener and select the ui-deploy branch. The service uses railway.toml.
2. Add PostgreSQL and set DATABASE_URL on the web service using a reference to PostgreSQL's private connection URL. Use a fresh database. Startup creates missing tables but does not migrate an existing schema.
3. Generate a strong random SECRET_KEY in the host's secret manager and keep it stable. Set COOKIE_SECURE=1. For persistent rate limits add Redis and reference REDIS_URL. Without Redis limits reset on restart and apply per process.
4. Generate an HTTPS domain for the web service. Test creating and opening a link in a separate browser. Check it again after a redeploy.
5. Optional Google login requires GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET with the HTTPS callback path /auth/google/callback. Password reset requires SMTP_USER and SMTP_PASS for Gmail SMTP and outbound access to port 465.

Before opening to a large audience, add abuse reporting and malicious destination screening, review click data retention (IP addresses and user agents), and configure database backups. Audit existing guest links if the old login flow was used. Ownership cannot reliably be recovered from current rows alone.

## Local checks

Use Python 3.12 in a virtual environment and install requirements.txt. Run python check_shortener.py for disposable SQLite tests. For local development set SECRET_KEY to a random value and run python app.py. The default local database is instance/shortener.db.
