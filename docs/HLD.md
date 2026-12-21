# High-level design

My Shortener lets a guest or account holder create a short URL and distribute it as text or a QR code. A visitor needs no account to open a link. The offline demo is independent of this architecture.

```mermaid
flowchart LR
  U[Browser or QR scanner] -->|HTTPS| P[Hosting proxy]
  P --> G[Gunicorn]
  G --> F[Flask routes and templates]
  F -->|SQLAlchemy over TLS| D[(Neon PostgreSQL)]
  F -->|HTTPS reset email| B[Brevo]
  B --> I[Account inbox]
  F -. optional .-> O[Google OAuth]
  F -. optional rate limits .-> R[(Redis)]
  F -->|302 Location| U
  U -->|Direct navigation| T[Destination website]
```

## Boundaries and trade-offs

- One Flask application owns the HTML, JSON API and redirects. This keeps cookies and API requests on the same origin. No separate frontend deployment is needed.
- PostgreSQL owns link mappings, users, events and reset codes. A database lookup on every redirect checks current expiry and deletion state. The shortener does not fetch destination pages.
- One Gunicorn worker with four threads is the initial deployment configuration. In-memory limits reset after a restart. Use a shared rate-limit store before adding workers. Email delivery is synchronous and can occupy a worker thread.
- The proxy must control forwarded client IP and scheme headers. Configure exactly one trusted proxy for the current ProxyFix settings. Restrict allowed hosts at the proxy because generated URLs use the request host.
- A sleeping web service or database increases first-request latency. Database outages prevent resolution. Email outages prevent recovery but do not disable existing redirects. A failed analytics write rolls back independently of the redirect.

## Operations

Use the [deployment guide](DEPLOY.md) and [release checklist](OPERATIONS.md). Monitor redirect latency, failed lookups, database connections, HTTP 5xx responses, email failures and remaining free quotas. The root health check verifies HTML rendering only. Probe a known short link separately to test the database path.

For larger traffic volumes, measure query plans before adding indexes or caching. Any future redirect cache must honor expiry, deletion and click accounting. Evaluate privacy and retention before collecting more analytics.
