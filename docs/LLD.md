# Low-level design

| Component | Responsibility |
| --- | --- |
| app.py and wsgi.py | Start local Flask or expose the Gunicorn application |
| shortener/web.py | App configuration, cookie auth, role checks, limits, HTTP handlers and redirect transactions |
| shortener/models.py | SQLAlchemy registry, relationships, password hashing and expiry checks |
| shortener/services/links.py | URL validation, alias generation and insert collision handling |
| shortener/services/otp.py and email.py | Generate and hash codes, send transactional email through Brevo |
| shortener/templates and static | Jinja pages, styles and same-origin fetch requests |
| tests/check_shortener.py | Disposable SQLite integration tests with mocked email delivery |

## Link lifecycle

```mermaid
sequenceDiagram
  participant C as Browser
  participant A as Flask
  participant P as PostgreSQL
  C->>A: POST /api/shorten
  A->>A: Apply quota, validate URL, alias and expiry
  A->>P: INSERT link with optional owner
  alt Duplicate alias
    P-->>A: Integrity error
    A->>P: Roll back
    A-->>C: 400 for custom alias or retry random alias
  else Created
    P-->>A: Commit
    A-->>C: 200 with short_url and slug
  end
  C->>A: GET /slug
  A->>P: Look up slug or legacy short value
  alt Missing or expired
    A-->>C: 404
  else Active
    A->>P: Increment clicks and insert event in one transaction
    A-->>C: 302 to saved destination
  end
```

Random aliases use six random bytes encoded as URL-safe text. A unique index handles concurrent insertions. The service retries up to five generated aliases. Guest links have no owner and stay unowned after login. QR generation encodes the short URL, preserving expiry and click tracking.

## Password recovery

1. Normalize the account email and limit requests by email and caller. For an eligible account lock its user row, retire previous codes and hash a new six-digit code with Argon2.
2. Send the plaintext code only to the registered inbox via HTTPS. Commit after provider acceptance. On delivery failure roll back and log a generic warning. The API returns a generic message for unknown accounts.
3. The browser submits email, code and new password together. PostgreSQL locks the user and latest code in the same order. Reject expired, missing, used or locked codes. Increment the attempt count for an incorrect code.
4. Commit the password hash and code consumption atomically. The user signs in again. Existing JWT sessions are not automatically revoked. SQLite tests do not exercise PostgreSQL row locking.

## HTTP contract

| Method and path | Input or authorization | Success |
| --- | --- | --- |
| POST /api/shorten | long_url, optional vanity and expires_days | 200 JSON with short_url, slug and expires_at |
| GET /qr/{slug} | Active link | 200 PNG |
| GET /{slug} | Active link | 302 redirect |
| POST /api/auth/signup | email and password | 201 plus JWT cookie |
| POST /api/auth/login | email and password | 200 plus JWT cookie |
| POST /api/auth/forgot-password | email | 200 generic message, 503 if unconfigured |
| POST /api/auth/reset-password | email, otp and new_password | 200 or 400 for invalid input |
| GET /dashboard | Signed-in user | HTML with owned links |
| POST /api/links/{id}/delete | Owner | Delete owned link |
| GET /admin | Administrator | Management page |

Use JSON for API requests. The application checks request origins for mutations. Cookie-based auth requires HTTPS in production. Keep JWT secrets and transactional credentials in the hosting provider's secret store.
