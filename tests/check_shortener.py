"""Run with python -m tests.check_shortener. Uses a disposable database."""

import os
import secrets

os.environ.update(SECRET_KEY=secrets.token_hex(32), DATABASE_URL="sqlite://")
from shortener.web import app
from shortener.models import db, Link

app.config.update(TESTING=True, JWT_COOKIE_SECURE=False)
with app.app_context():
    db.create_all()

client = app.test_client()
url = "https://example.com/path?q=1"
response = client.post("/api/shorten", json=dict(long_url=url, expires_days=2))
assert response.status_code == 200, response.data
key = response.json["slug"]
for _ in range(2):
    assert client.get("/" + key).location == url
assert client.get("/qr/" + key).mimetype == "image/png"
assert (
    client.post("/api/shorten", json=dict(long_url="ftp://example.com")).status_code
    == 400
)
assert (
    client.post("/api/shorten", json=dict(long_url=url, vanity="admin")).status_code
    == 400
)
payload = dict(email="test@example.org", password=secrets.token_urlsafe())
assert client.post("/api/auth/signup", json=payload).status_code == 201
client.get("/logout")
assert client.post("/api/auth/login", json=payload).status_code == 200
assert client.get("/dashboard").status_code == 200
with app.app_context():
    link = Link.query.filter_by(slug=key).one()
    assert link.owner_id is None and link.clicks == 2
print("Shortener checks passed")

from unittest.mock import patch
from shortener.models import PasswordResetOTP, now_utc
from datetime import timedelta
import re

client.get("/logout")
assert client.get("/forgot").status_code == 200
email = payload["email"]
password = secrets.token_urlsafe()


def reset(code):
    return client.post(
        "/api/auth/reset-password",
        json={"email": email, "new_password": password, "otp": code},
    ).status_code


with (
    patch.dict(os.environ, BREVO_API_KEY="fake", BREVO_SENDER_EMAIL="test@example.org"),
    patch("shortener.services.email.requests.post") as send,
):
    send.return_value.status_code = 201

    def issue():
        assert (
            client.post("/api/auth/forgot-password", json={"email": email}).status_code
            == 200
        )
        return re.search(r"\d{6}", send.call_args.kwargs["json"]["textContent"]).group()

    code = issue()
    assert reset(None) == 400
    for _ in range(5):
        assert reset("000000") == 400
    assert reset(code) == 400
    code = issue()
    with app.app_context():
        PasswordResetOTP.query.update({"expires_at": now_utc() - timedelta(seconds=1)})
        db.session.commit()
    assert reset(code) == 400
    code = issue()
    assert reset(code) == 200
    assert reset(code) == 400
    assert client.post("/api/auth/login", json=payload).status_code == 401
    assert (
        client.post(
            "/api/auth/login", json=dict(email=email, password=password)
        ).status_code
        == 200
    )
print("Email reset checks passed with mocked delivery")

# An alias conflict must leave the session usable and the first target intact.
alias = dict(long_url=url, vanity="demo-event")
assert client.post("/api/shorten", json=alias).status_code == 200
assert (
    client.post(
        "/api/shorten", json={**alias, "long_url": "https://example.org"}
    ).status_code
    == 400
)
assert client.get("/demo-event").location == url
assert client.get("/me").status_code == 200
assert client.get("/").status_code == 200
assert client.get("/static/home.css").status_code == 200
print("Alias and web asset checks passed")

from shortener.models import User

with app.app_context():
    link_id = Link.query.filter_by(slug="demo-event").one().id
route = f"/admin/set_expiry/{link_id}"
assert client.post(route, data={"days": 2}).status_code == 403
with app.app_context():
    User.query.filter_by(email=email).one().role = "admin"
    db.session.commit()
with patch("shortener.web.invalidate_cached_keys"):
    assert client.post(route, data={"days": 2}).status_code == 302
with app.app_context():
    expiry = db.session.get(Link, link_id).expires_at
    assert timedelta(hours=47) < expiry - now_utc() <= timedelta(days=2)
print("Admin expiry checks passed")
