# Release and recovery checklist

1. Work on a feature branch. Run make check in an activated Python environment with Node.js installed. Inspect the diff for credentials. Never commit .env files.
2. For schema changes compare the ORM with the baseline and test against a separate PostgreSQL database. Record the current commit and confirm the recovery plan.
3. Review the host's free quotas and billing requirements. If asked for a card, stop. The offline demo works locally with make demo. The real service needs a persistent HTTPS origin and access to PostgreSQL and Brevo over the network.
4. Configure secrets outside the repository. Revoke exposed keys immediately, review provider logs, issue replacements, update the secret store and restart. Do not include keys, reset codes, emails or connection strings in support screenshots.
5. Before public promotion, implement abuse reporting and destination screening, define IP and user-agent retention, verify administrator access controls and plan session revocation after password resets. No automatic cleanup job is included.
6. Smoke-test signup, alias conflicts, QR scans, redirects, expiry, ownership, OTP delivery and failed reuse. Restart the service and check that an existing link still resolves. Check mobile layout and keyboard navigation.
7. If a release breaks redirects, restore the last known working application version with the same environment. Check schema compatibility first. Do not drop tables or rerun the baseline as a rollback.
