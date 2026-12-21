"""Destination validation and atomic alias allocation."""

import re
import secrets
from urllib.parse import urlparse

from sqlalchemy.exc import IntegrityError

from ..models import Link, db


def normalize_and_validate_url(raw_url: str):
    raw_url = (raw_url or "").strip()
    if not raw_url:
        return None, "URL cannot be empty"

    if len(raw_url) > 2048 or re.search(r"[\s\\\x00-\x1f]", raw_url):
        return None, "Enter a valid URL without spaces"
    if "://" in raw_url and not raw_url.startswith(("http://", "https://")):
        return None, "Only HTTP and HTTPS links are supported"
    if not (raw_url.startswith("http://") or raw_url.startswith("https://")):
        raw_url = "https://" + raw_url

    try:
        parsed = urlparse(raw_url)
        if (
            not parsed.hostname
            or "." not in parsed.hostname
            or parsed.username is not None
        ):
            return None, "Enter a domain like example.com"
        _ = parsed.port
    except Exception:
        return None, "URL format is invalid"

    # Must have scheme and host part
    if parsed.scheme not in ("http", "https"):
        return None, "Only http and https URLs are allowed"

    if not parsed.netloc:
        return None, "URL must have a domain (like example.com)"

    return raw_url, None


def create_link(long_url, expires_at=None, vanity_slug=None, owner_id=None):
    for _ in range(5):
        slug = vanity_slug or secrets.token_urlsafe(6)
        link = Link(
            long=long_url,
            expires_at=expires_at,
            owner_id=owner_id,
            slug=slug,
            short=slug,
            vanity=bool(vanity_slug),
        )
        db.session.add(link)
        try:
            db.session.commit()
            return link, None
        except IntegrityError:
            db.session.rollback()
            if not Link.query.filter(
                (Link.slug == slug) | (Link.short == slug)
            ).first():
                raise
            if vanity_slug:
                return None, "Vanity slug already taken"
    return None, "Could not allocate a link. Please try again."
