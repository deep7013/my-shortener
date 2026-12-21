"""Run with python check_shortener.py. Uses a disposable database."""
import os
import secrets

os.environ.update(SECRET_KEY=secrets.token_hex(32), DATABASE_URL="sqlite://")
from app import app, db, Link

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
assert client.post("/api/shorten", json=dict(long_url="ftp://example.com")).status_code == 400
assert client.post("/api/shorten", json=dict(long_url=url, vanity="admin")).status_code == 400
payload = dict(email="test@example.org", password=secrets.token_urlsafe())
assert client.post("/api/auth/signup", json=payload).status_code == 201
client.get("/logout")
assert client.post("/api/auth/login", json=payload).status_code == 200
assert client.get("/dashboard").status_code == 200
with app.app_context():
    link = Link.query.filter_by(slug=key).one()
    assert link.owner_id is None and link.clicks == 2
print("Shortener checks passed")
