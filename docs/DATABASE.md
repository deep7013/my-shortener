# Database design

The source model is [shortener/models.py](../shortener/models.py). The [PostgreSQL baseline](../database/schema.sql) creates the four tables in an empty database. Do not replay it on an initialized database.

```mermaid
erDiagram
    USER o|--o{ LINK : owns
    USER o|--o{ CLICK_EVENT : visits
    LINK ||--o{ CLICK_EVENT : records
    USER o|..o{ PASSWORD_RESET_OTP : "matched by email"
    USER {
        int id PK
        varchar email UK
        varchar password_hash
        varchar google_id
        varchar role
        timestamp created_at
    }
    LINK {
        int id PK
        varchar slug UK
        varchar short UK
        text long
        int owner_id FK
        timestamp created_at
        int clicks
        timestamp last_clicked
        timestamptz expires_at
        boolean vanity
    }
    CLICK_EVENT {
        int id PK
        int link_id FK
        int user_id FK
        varchar ip_address
        text user_agent
        timestamp created_at
    }
    PASSWORD_RESET_OTP {
        int id PK
        varchar email
        varchar otp_hash
        timestamp expires_at
        int attempts
        boolean used
        timestamp created_at
        timestamp verified_at
    }
```

## Integrity and lifecycle

- PostgreSQL requires double quotes around the lowercase table name `"user"`. Email is unique. Google-only accounts can have a null password hash.
- Deleting a user cascades to owned links. Guest ownership is null. Deleting a link cascades to its click events. Deleting a visitor sets their user ID on surviving events to null.
- Reset records are matched by email in application code. There is no email foreign key or automatic cascade. Remove stale records as part of a retention policy.
- The schema has four primary key indexes, one unique email index, two unique alias indexes, a destination index and a reset email index. Investigate indexes on link.owner_id and click_event.link_id as data grows.
- Link expiry stores a timezone-aware instant. Other timestamps follow the application's UTC convention. Multiple field defaults are applied by SQLAlchemy, so use the service for writes.

## Safe changes

Review schema diffs on a disposable database before applying production changes. Keep numbered forward migration scripts and their rollback procedures in database/. Test restores before destructive changes. Startup create_all creates missing tables only. It cannot upgrade existing columns.
