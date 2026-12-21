import io
import logging
import os
import re
from datetime import timedelta
from functools import wraps

import qrcode
from authlib.common.security import generate_token
from authlib.integrations.flask_client import OAuth
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    unset_jwt_cookies,
    verify_jwt_in_request,
)
from flask_migrate import Migrate
from sqlalchemy import func, or_
from werkzeug.middleware.proxy_fix import ProxyFix

from .models import ClickEvent, Link, PasswordResetOTP, User, db, now_utc
from .services.cache import invalidate_cached_keys
from .services.email import send_email
from .services.links import create_link, normalize_and_validate_url
from .services.otp import generate_otp, hash_otp, verify_otp

GOOGLE_ENABLED = bool(
    os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET")
)


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user_id = int(get_jwt_identity())
        user = db.session.get(User, user_id)

        if not user or user.role != "admin":
            abort(403)

        return fn(*args, **kwargs)

    return wrapper


# ---------- Logging ----------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------- App & DB config ----------
app = Flask("shortener")
app.secret_key = os.environ["SECRET_KEY"]
# ---------------- JWT Cookie Config ----------------

app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(days=7)

app.config["JWT_TOKEN_LOCATION"] = ["cookies"]
app.config["JWT_ACCESS_COOKIE_NAME"] = "access_token_cookie"
app.config["JWT_COOKIE_SECURE"] = (
    os.getenv("RAILWAY_ENVIRONMENT") is not None or os.getenv("COOKIE_SECURE") == "1"
)
app.config["JWT_COOKIE_SAMESITE"] = "Lax"
app.config["JWT_COOKIE_CSRF_PROTECT"] = False  # enable later
jwt = JWTManager(app)


@app.before_request
def check_origin():
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        if request.headers.get(
            "Origin", request.host_url.rstrip("/")
        ) != request.host_url.rstrip("/"):
            abort(403)
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)


@jwt.unauthorized_loader
def unauthorized(reason):
    return jsonify({"error": "UNAUTHORIZED", "message": "Login required"}), 401


def rate_limit_key():
    try:
        verify_jwt_in_request(optional=True)
        uid = get_jwt_identity()
        if uid:
            return f"user:{uid}"
    except:
        pass
    return f"anon:{request.remote_addr}"


oauth = OAuth(app)
oauth.register(
    name="google",
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)


def is_authenticated():
    try:
        verify_jwt_in_request(optional=True)
        return get_jwt_identity() is not None
    except Exception:
        return False


def get_optional_user_id():
    try:
        verify_jwt_in_request(optional=True)
        uid = get_jwt_identity()
        return int(uid) if uid else None
    except Exception:
        return None


@app.route("/dashboard")
@jwt_required()
def dashboard():
    user_id = int(get_jwt_identity())
    user = User.query.get_or_404(user_id)
    if not user:
        abort(404)
    # Links owned by this user
    links = (
        db.session.query(
            Link,
            func.count(ClickEvent.id).label("total_clicks"),
            func.count(func.distinct(ClickEvent.ip_address)).label("unique_clicks"),
            func.max(ClickEvent.created_at).label("last_click"),
        )
        .outerjoin(ClickEvent, ClickEvent.link_id == Link.id)
        .filter(Link.owner_id == user.id)
        .group_by(Link.id)
        .order_by(Link.created_at.desc())
        .all()
    )
    last_shortened = (
        Link.query.filter(Link.owner_id == user.id)
        .order_by(Link.created_at.desc())
        .first()
    )
    last_used = (
        db.session.query(Link)
        .filter(Link.owner_id == user.id)
        .filter(Link.last_clicked.isnot(None))
        .order_by(Link.last_clicked.desc())
        .first()
    )

    return render_template(
        "dashboard.html",
        user=user,
        links=links,
        last_shortened=last_shortened,
        last_used=last_used,
    )


@app.route("/logout")
def logout():
    response = redirect(url_for("index"))
    unset_jwt_cookies(response)
    return response


@app.route("/login/google")
def login_google():
    if not GOOGLE_ENABLED:
        abort(404)
    nonce = generate_token(16)
    session["google_nonce"] = nonce

    redirect_uri = url_for("google_callback", _external=True)
    return oauth.google.authorize_redirect(
        redirect_uri, nonce=nonce, prompt="select_account"
    )


@app.route("/auth/google/callback")
def google_callback():
    token = oauth.google.authorize_access_token()
    nonce = session.pop("google_nonce", None)

    userinfo = oauth.google.parse_id_token(token, nonce=nonce)
    email = userinfo["email"]
    google_id = userinfo["sub"]

    user = User.query.filter_by(email=email).first()
    if not user:
        return redirect(url_for("index", error="GOOGLE_USER_NOT_FOUND"))

    access_token = create_access_token(identity=str(user.id))

    # 🔑 ROLE BASED REDIRECT
    if user.role == "admin":
        redirect_url = url_for("admin")
    else:
        redirect_url = url_for("dashboard")

    response = redirect(redirect_url)
    set_access_cookies(response, access_token)
    return response


@app.route("/api/admin/users/<int:user_id>", methods=["DELETE"])
@jwt_required()
@admin_required
def admin_delete_user(user_id):
    admin_id = int(get_jwt_identity())

    if admin_id == user_id:
        return jsonify({"error": "Admin cannot delete self"}), 400

    user = User.query.get_or_404(user_id)

    for link in user.links:
        invalidate_cached_keys(link.slug, link.short)

    db.session.delete(user)
    db.session.commit()

    return jsonify(
        {"message": "User deleted successfully", "deleted_user_id": user_id}
    ), 200


oauth.register(
    name="github",
    client_id=os.getenv("GITHUB_CLIENT_ID"),
    client_secret=os.getenv("GITHUB_CLIENT_SECRET"),
    access_token_url="https://github.com/login/oauth/access_token",
    authorize_url="https://github.com/login/oauth/authorize",
    api_base_url="https://api.github.com/",
    client_kwargs={"scope": "user:email"},
)


@app.route("/whoami")
@jwt_required()
def whoami():
    user_id = get_jwt_identity()
    user = User.query.get(int(user_id))
    return jsonify({"email": user.email, "provider": user.provider, "role": user.role})


if (os.getenv("RENDER") or os.getenv("RAILWAY_ENVIRONMENT")) and not os.getenv(
    "DATABASE_URL"
):
    raise RuntimeError("Connect PostgreSQL and set DATABASE_URL before deployment")
database_url = os.getenv("DATABASE_URL", "sqlite:///shortener.db")
app.config["SQLALCHEMY_DATABASE_URI"] = database_url.replace(
    "postgres://", "postgresql://", 1
)
if database_url.startswith(("postgres://", "postgresql://")):
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
migrate = Migrate(app, db)

app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=0, x_prefix=1)


# ---------- Optional rate limiter ----------
def rate_limit_decorator(rule):
    return lambda f: f


try:
    from flask_limiter import Limiter

    limiter = Limiter(
        key_func=rate_limit_key,
        storage_uri=os.getenv("REDIS_URL", "memory://"),
        app=app,
        default_limits=[],
    )

    def rate_limit_decorator(rule):
        return limiter.limit(rule)

except Exception as e:
    logger.warning(f"Rate limiter disabled: {e}")


def dynamic_limit():
    try:
        verify_jwt_in_request(optional=True)
        if get_jwt_identity():
            return "10 per hour"
    except Exception:
        pass

    return "5 per hour"


@limiter.request_filter
def limit_exceeded_redirect():
    return False


@app.errorhandler(429)
def ratelimit_handler(e):
    if not is_authenticated():
        return jsonify(
            {
                "error": "LOGIN_REQUIRED",
                "message": "Free limit reached. Please sign in.",
            }
        ), 401

    return jsonify(
        {"error": "RATE_LIMIT", "message": "Too many requests. Try later."}
    ), 429


def reset_email():
    data = request.get_json(silent=True)
    email = data.get("email") if isinstance(data, dict) else None
    return email.strip().lower() if isinstance(email, str) else ""


@app.post("/api/auth/forgot-password")
@limiter.limit("8 per hour")
@limiter.limit("3 per hour", key_func=reset_email)
def forgot_password():
    email = reset_email()
    if not email or len(email) > 120:
        return jsonify(error="Enter your email address."), 400
    if not os.getenv("BREVO_API_KEY") or not os.getenv("BREVO_SENDER_EMAIL"):
        return jsonify(error="Email recovery is unavailable."), 503

    user = User.query.filter_by(email=email).with_for_update().first()
    if user and user.password_hash:
        code = generate_otp()
        PasswordResetOTP.query.filter_by(email=email, used=False).update({"used": True})
        db.session.add(
            PasswordResetOTP(
                email=email,
                otp_hash=hash_otp(code),
                expires_at=now_utc() + timedelta(minutes=10),
            )
        )
        if not send_email(
            user.email,
            "My Shortener password reset",
            f"Your code is {code}. It expires in 10 minutes. "
            "Do not share it. Ignore this email if you did not request it.",
        ):
            db.session.rollback()
            logger.warning("Password reset email delivery failed")
        else:
            db.session.commit()
    return jsonify(
        message="If you have a password account, check your inbox and spam folder for a six-digit code."
    )


@app.post("/api/auth/reset-password")
@limiter.limit("12 per hour")
def reset_password():
    email = reset_email()
    if not email:
        return jsonify(error="Email required."), 400
    data = request.get_json()
    password = data.get("new_password")
    code = data.get("otp")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        return jsonify(error="Use 8 to 128 characters for your password."), 400
    if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
        return jsonify(error="Enter the six-digit email code."), 400

    user = User.query.filter_by(email=email).with_for_update().first()
    record = (
        PasswordResetOTP.query.filter_by(email=email)
        .order_by(PasswordResetOTP.id.desc())
        .with_for_update()
        .first()
    )
    if (
        not user
        or not user.password_hash
        or not record
        or record.used
        or record.attempts >= 5
        or record.expires_at <= now_utc()
    ):
        return jsonify(error="Code invalid or expired. Request a new code."), 400
    if not verify_otp(code, record.otp_hash):
        record.attempts += 1
        db.session.commit()
        return jsonify(
            error="Incorrect code. Request a new one after five failed attempts."
        ), 400

    record.used = True
    record.verified_at = now_utc()
    user.set_password(password)
    db.session.commit()
    return jsonify(message="Password updated. Sign in with your new password.")


@app.route("/forgot")
def forgot():
    return render_template("forgot.html")


def build_short_url(slug: str) -> str:
    return request.host_url + slug


@app.route("/")
def index():
    return render_template("index.html", google_enabled=GOOGLE_ENABLED)


@app.route("/api/admin/users", methods=["GET"])
@jwt_required()
@admin_required
def admin_list_users():
    users = User.query.order_by(User.created_at.desc()).all()

    return jsonify(
        [
            {
                "id": u.id,
                "email": u.email,
                "role": u.role,
                "created_at": u.created_at.isoformat(),
                "link_count": len(u.links),
            }
            for u in users
        ]
    )


@app.route("/shorten", methods=["POST"])
def shorten():

    abort(404)


@app.route("/api/admin/poll", methods=["GET"])
@jwt_required()
@admin_required
def admin_poll():
    data = (
        db.session.query(
            Link.id,
            Link.slug,
            Link.long,
            db.func.count(ClickEvent.id).label("clicks"),
            db.func.max(ClickEvent.created_at).label("last_click"),
        )
        .outerjoin(ClickEvent, ClickEvent.link_id == Link.id)
        .group_by(Link.id)
        .order_by(Link.created_at.desc())
        .all()
    )

    return jsonify(
        [
            {
                "id": l.id,
                "slug": l.slug,
                "long": l.long,
                "clicks": l.clicks,
                "last_click": l.last_click.isoformat() if l.last_click else None,
            }
            for l in data
        ]
    )


@app.route("/api/shorten", methods=["POST"])
@limiter.limit(dynamic_limit)
def api_shorten():
    verify_jwt_in_request(optional=True)
    user_id = get_jwt_identity()

    data = request.get_json()
    if not isinstance(data, dict) or "long_url" not in data:
        return jsonify({"error": "long_url is required"}), 400

    raw_url = data.get("long_url")
    if not isinstance(raw_url, str) or not isinstance(data.get("vanity") or "", str):
        return jsonify(error="Invalid URL or alias"), 400
    vanity_slug = (data.get("vanity") or "").strip() or None
    expires_days = data.get("expires_days")

    # ✅ SLUG VALIDATION (SAFE)
    if vanity_slug:
        if "/" + vanity_slug in {rule.rule for rule in app.url_map.iter_rules()}:
            return jsonify(error="This alias is reserved"), 400
        if not re.fullmatch(r"[a-zA-Z0-9_-]{3,30}", vanity_slug):
            return jsonify(
                {
                    "error": "Slug must be 3–30 chars and contain only letters, numbers, - or _"
                }
            ), 400

    long_url, error = normalize_and_validate_url(raw_url)
    if error:
        return jsonify({"error": error}), 400

    expires_at = None
    if expires_days is not None:
        try:
            d = int(expires_days)
            if d < 1:
                raise ValueError
            expires_at = now_utc() + timedelta(days=d)
        except Exception:
            return jsonify({"error": "Invalid expiry days"}), 400

    link, err = create_link(
        long_url,
        expires_at=expires_at,
        vanity_slug=vanity_slug,
        owner_id=int(user_id) if user_id else None,
    )

    if err:
        return jsonify({"error": err}), 400

    slug = link.slug or link.short
    short_url = build_short_url(slug)

    return jsonify(
        {
            "long_url": long_url,
            "short_url": short_url,
            "slug": slug,
            "expires_at": link.expires_at.isoformat() if link.expires_at else None,
            "vanity": link.vanity,
            "logged_in": bool(user_id),
        }
    ), 200


# ---------- Redirect ----------
@app.route("/<key>")
def follow(key):
    link = Link.query.filter(or_(Link.slug == key, Link.short == key)).first()

    if not link or link.is_expired():
        abort(404)

    destination = link.long
    user_id = get_optional_user_id()
    try:
        # Increment in SQL so simultaneous redirects do not lose clicks.
        Link.query.filter_by(id=link.id).update(
            {Link.clicks: Link.clicks + 1, Link.last_clicked: now_utc()},
            synchronize_session=False,
        )
        db.session.add(
            ClickEvent(
                link_id=link.id,
                user_id=int(user_id) if user_id else None,
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string,
            )
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.warning("Could not record redirect analytics")
    return redirect(destination)


# ---------- QR ----------
@app.route("/qr/<key>")
def qr(key):
    link = Link.query.filter(or_(Link.slug == key, Link.short == key)).first()
    if not link or link.is_expired():
        return abort(404)

    target = link.slug or link.short
    url = build_short_url(target)

    img = qrcode.make(url)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png", download_name=f"{key}.png")


@app.route("/admin")
@jwt_required()
@admin_required
def admin():
    admin_user = db.session.get(User, int(get_jwt_identity()))
    if not admin_user:
        abort(404)

    users = (
        db.session.query(User, func.count(ClickEvent.id).label("click_count"))
        .outerjoin(ClickEvent, ClickEvent.user_id == User.id)
        .group_by(User.id)
        .order_by(User.created_at.desc())
        .all()
    )

    links = Link.query.order_by(Link.created_at.desc()).all()

    return render_template(
        "admin.html",
        users=users,
        links=links,
        current_user=admin_user,  # ✅ GUARANTEED
    )


@app.route("/api/admin/analytics/links", methods=["GET"])
@jwt_required()
@admin_required
def admin_link_analytics():
    results = (
        db.session.query(
            Link.id,
            Link.slug,
            Link.long,
            db.func.count(ClickEvent.id).label("clicks"),
            db.func.max(ClickEvent.created_at).label("last_click"),
        )
        .outerjoin(ClickEvent, ClickEvent.link_id == Link.id)
        .group_by(Link.id)
        .order_by(db.func.count(ClickEvent.id).desc())
        .all()
    )

    return jsonify(
        [
            {
                "link_id": r.id,
                "slug": r.slug,
                "long_url": r.long,
                "clicks": r.clicks,
                "last_click": r.last_click.isoformat() if r.last_click else None,
            }
            for r in results
        ]
    )


@app.route("/api/admin/analytics/users", methods=["GET"])
@jwt_required()
@admin_required
def admin_user_analytics():
    results = (
        db.session.query(
            User.id, User.email, db.func.count(ClickEvent.id).label("clicks")
        )
        .outerjoin(ClickEvent, ClickEvent.user_id == User.id)
        .group_by(User.id)
        .order_by(db.func.count(ClickEvent.id).desc())
        .all()
    )

    return jsonify(
        [{"user_id": r.id, "email": r.email, "clicks": r.clicks} for r in results]
    )


@app.route("/admin/delete/<int:link_id>", methods=["POST"])
@jwt_required()
@admin_required
def admin_delete(link_id):
    link = db.session.get(Link, link_id)
    if not link:
        flash("Link not found.")
        return redirect(url_for("admin"))

    invalidate_cached_keys(link.slug, link.short)

    db.session.delete(link)
    db.session.commit()
    flash("Link deleted.")

    return redirect(url_for("admin"))


@app.route("/admin/set_expiry/<int:link_id>", methods=["POST"])
@jwt_required()
@admin_required
def admin_set_expiry(link_id):
    days = (request.form.get("days", "") or "").strip()
    link = db.session.get(Link, link_id)
    if link:
        try:
            d = int(days)
            if d < 1:
                raise ValueError("Negative expiry not allowed")
            link.expires_at = now_utc() + timedelta(days=d)
            db.session.commit()
            flash("Expiry updated.")

            # Invalidate cache so new TTL is applied
            invalidate_cached_keys(link.slug, link.short)

        except Exception:
            flash("Invalid expiry value.")
    else:
        flash("Link not found.")
    return redirect(url_for("admin"))


@app.route("/api/auth/signup", methods=["POST"])
@rate_limit_decorator("10 per hour")
def signup():
    data = request.get_json(silent=True) or {}

    email = (data.get("email") or "").strip().lower()
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Email and password required"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "User already exists"}), 409

    user = User(email=email)
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    access_token = create_access_token(identity=str(user.id))

    response = jsonify({"msg": "Signup successful"})
    set_access_cookies(response, access_token)  # ✅ THIS LINE FIXES IT
    return response, 201


@app.route("/api/auth/login", methods=["POST"])
@limiter.limit("15 per minute")
def login():
    data = request.get_json() or {}

    email = (data.get("email") or "").strip().lower()
    password = data.get("password")

    user = User.query.filter_by(email=email).first()

    if not user or not user.password_hash or not user.check_password(password):
        return jsonify({"error": "Invalid credentials"}), 401

    access_token = create_access_token(identity=str(user.id))
    response = jsonify({"msg": "Login successful"})
    set_access_cookies(response, access_token)
    return response, 200


@app.route("/signup")
def signup_page():
    return render_template("signup.html")


@app.route("/api/admin/panel", methods=["GET"])
@admin_required
def admin_panel():
    return jsonify({"msg": "Welcome admin"})


@app.route("/api/links/<int:link_id>/delete", methods=["POST"])
@jwt_required()
def user_delete_link(link_id):
    user_id = int(get_jwt_identity())

    link = db.session.get(Link, link_id)
    if not link:
        return jsonify({"error": "LINK_NOT_FOUND"}), 404

    if link.owner_id != user_id:
        return jsonify({"error": "FORBIDDEN"}), 403

    invalidate_cached_keys(link.slug, link.short)

    db.session.delete(link)
    db.session.commit()

    return jsonify({"message": "Link deleted"}), 200


@app.route("/me")
@jwt_required()
def me():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if not user:
        return jsonify({"error": "User not found"}), 404

    return jsonify(
        {
            "email": user.email,
            "auth_provider": "google" if user.google_id else "password",
            "role": user.role,
        }
    )
