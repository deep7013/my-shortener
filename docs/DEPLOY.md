# My Shortener

## Free deployment with Render and Neon

Use a Render workspace without a payment method and a Neon Free organization. Stop if asked to add billing details, upgrade or accept a trial.

1. Create a fresh Neon Free PostgreSQL project. Keep the pooled connection string with SSL enabled private.
2. In Render create a Blueprint from deep7013/my-shortener on branch ui-deploy. Select render.yaml. Verify the only resource is one Free web service.
3. Supply the Neon connection string in the Render DATABASE_URL secret field. Render generates SECRET_KEY. Startup creates tables in a fresh database.
4. Check the assigned HTTPS address. Create a short link and open it in a separate browser. Verify it again after a restart.

Render Free sleeps after 15 idle minutes. Free quotas can interrupt service. Rate limits are in memory and reset on restart. For password recovery verify a sender on Brevo Free, then set BREVO_SENDER_EMAIL and BREVO_API_KEY in the Render Blueprint prompts. Use the HTTPS API key, never an SMTP password. Test delivery to an account you control. Google login needs separate OAuth credentials.

Before opening to a large audience, add abuse reporting and malicious destination screening, review click data retention (IP addresses and user agents), and configure database backups. Audit existing guest links if the old login flow was used. Ownership cannot reliably be recovered from current rows alone.

## Local checks

Use Python 3.12 in a virtual environment and install requirements.txt. Run python -m tests.check_shortener for disposable SQLite tests. For local development set SECRET_KEY to a random value and run python app.py. The default local database is instance/shortener.db.
