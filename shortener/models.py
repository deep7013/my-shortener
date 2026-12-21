"""SQLAlchemy schema shared by the web application and tests."""

from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from passlib.hash import argon2

db = SQLAlchemy()


def now_utc():
    return datetime.utcnow()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)

    password_hash = db.Column(db.String(255), nullable=True)
    google_id = db.Column(db.String(255), nullable=True)

    role = db.Column(db.String(20), default="user")
    created_at = db.Column(db.DateTime, default=now_utc)

    # ✅ ADD THIS BLOCK
    links = db.relationship(
        "Link", backref="owner", cascade="all, delete-orphan", passive_deletes=True
    )

    def set_password(self, password):
        self.password_hash = argon2.hash(password)

    def check_password(self, password):
        return argon2.verify(password, self.password_hash)

    def __repr__(self):
        return f"<User {self.email}>"


class Link(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), unique=True, index=True, nullable=True)
    short = db.Column(db.String(64), unique=True, index=True, nullable=True)
    long = db.Column(db.Text, nullable=False, index=True)
    owner_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=True
    )

    created_at = db.Column(db.DateTime, default=now_utc)
    clicks = db.Column(db.Integer, default=0)
    last_clicked = db.Column(db.DateTime, nullable=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    vanity = db.Column(db.Boolean, default=False)

    # ✅ ADD THIS
    def is_expired(self):
        if self.expires_at is None:
            return False
        return self.expires_at <= datetime.now(
            self.expires_at.tzinfo or timezone.utc
        ).replace(tzinfo=self.expires_at.tzinfo)


class ClickEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    link_id = db.Column(
        db.Integer, db.ForeignKey("link.id", ondelete="CASCADE"), nullable=False
    )

    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True
    )

    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=now_utc)


class PasswordResetOTP(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    email = db.Column(db.String(120), index=True, nullable=False)

    otp_hash = db.Column(db.String(255), nullable=False)

    expires_at = db.Column(db.DateTime, nullable=False)

    attempts = db.Column(db.Integer, default=0)

    used = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=now_utc)

    verified_at = db.Column(db.DateTime, nullable=True)
