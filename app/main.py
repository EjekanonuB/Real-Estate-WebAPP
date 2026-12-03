import hashlib
import html
import logging
import os
import re
import secrets
import smtplib
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
import stripe
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi import Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.database import SessionLocal, get_db
from app.email_delivery import send_account_email
from app.models import Account, AccountToken, BillingWebhookEvent, Inquiry, ListingReport, Property
from app.schemas import (
    AccountLogin,
    AccountRegistration,
    AccountResponse,
    BillingPlanRequest,
    EmailRequest,
    InquiryCreate,
    ListingReportCreate,
    ManagedPropertyResponse,
    ModerationAction,
    PasswordResetComplete,
    PropertyInput,
    PropertyResponse,
    ReportReview,
    TokenRequest,
)


ROOT_DIR = Path(__file__).resolve().parent.parent
MEDIA_DIR = Path(os.getenv("MEDIA_DIR", str(ROOT_DIR / "media"))).resolve()
PASSWORD_HASHER = PasswordHasher()
LOGGER = logging.getLogger("janora")
PLAN_LIMITS = {"free": 3, "pro": 25, "agency": None}
PLAN_PRICES = {
    "free": Decimal("0"),
    "pro": Decimal("29"),
    "agency": Decimal("79"),
}
ACTIVE_LISTING_STATUSES = ("pending_review", "published", "suspended")
DATABASE_URL_IS_SQLITE = os.getenv(
    "DATABASE_URL", "sqlite:///./janora.db"
).startswith("sqlite")
APP_ENV = os.getenv("APP_ENV", "development").lower()
SESSION_SECRET = os.getenv("SESSION_SECRET")
if APP_ENV == "production" and not SESSION_SECRET:
    raise RuntimeError("SESSION_SECRET must be set in production")

app = FastAPI(title="Janora Real Estate", docs_url=None, redoc_url=None)
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET or "janora-local-development-secret-change-before-deploy",
    max_age=60 * 60 * 24 * 14,
    same_site="lax",
    https_only=os.getenv(
        "SESSION_COOKIE_SECURE", "true" if APP_ENV == "production" else "false"
    ).lower()
    in {"1", "true", "yes"},
)

allowed_hosts = [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
    if host.strip()
]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
if allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' https://images.unsplash.com data:; "
        "style-src 'self'; font-src 'self'; script-src 'self'; connect-src 'self'; "
        "form-action 'self'; frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
    )
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.on_event("startup")
def initialize_database():
    if DATABASE_URL_IS_SQLITE:
        config = Config(str(ROOT_DIR / "alembic.ini"))
        config.set_main_option("script_location", str(ROOT_DIR / "migrations"))
        command.upgrade(config, "head")
    seed_enabled = os.getenv(
        "SEED_DEMO_DATA", "true" if DATABASE_URL_IS_SQLITE else "false"
    ).lower() in {"1", "true", "yes"}
    if seed_enabled:
        with SessionLocal() as db:
            if db.query(Property.id).first() is None:
                db.add_all(DEMO_PROPERTIES)
                db.commit()


DEMO_PROPERTIES = [
    Property(
        slug="jos-rayfield-residence",
        title="A hillside home in Rayfield",
        city="Jos",
        country="Nigeria",
        neighborhood="Rayfield",
        property_type="House",
        status="sale",
        price=Decimal("85000000"),
        currency="NGN",
        bedrooms=4,
        bathrooms=3,
        area_sqm=Decimal("245"),
        image_url="https://images.unsplash.com/photo-1600210492486-724fe5c67fb0?auto=format&fit=crop&w=1200&q=85",
        description="A spacious family home in Rayfield, with generous living areas and room to enjoy Jos's cooler highland climate.",
        featured=True,
    ),
    Property(
        slug="lagos-ikoyi-residence",
        title="A calm retreat in Ikoyi",
        city="Lagos",
        country="Nigeria",
        neighborhood="Ikoyi",
        property_type="Townhouse",
        status="sale",
        price=Decimal("850000000"),
        currency="NGN",
        bedrooms=4,
        bathrooms=3,
        area_sqm=Decimal("320"),
        image_url="https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=1200&q=85",
        description="A well-proportioned townhouse in Ikoyi with bright interiors, a private outdoor space and room for family life.",
        featured=True,
    ),
    Property(
        slug="abuja-maitama-apartment",
        title="Light-filled living in Maitama",
        city="Abuja",
        country="Nigeria",
        neighborhood="Maitama",
        property_type="Apartment",
        status="sale",
        price=Decimal("385000000"),
        currency="NGN",
        bedrooms=3,
        bathrooms=2,
        area_sqm=Decimal("210"),
        image_url="https://images.unsplash.com/photo-1600566753086-00f18fb6b3ea?auto=format&fit=crop&w=1200&q=85",
        description="A contemporary Maitama apartment with an open-plan living area, comfortable bedrooms and convenient city access.",
        featured=False,
    ),
    Property(
        slug="port-harcourt-gra-home",
        title="A welcoming home in GRA",
        city="Port Harcourt",
        country="Nigeria",
        neighborhood="Old GRA",
        property_type="House",
        status="rent",
        price=Decimal("18000000"),
        currency="NGN",
        bedrooms=4,
        bathrooms=4,
        area_sqm=Decimal("280"),
        image_url="https://images.unsplash.com/photo-1600607687920-4e2a09cf159d?auto=format&fit=crop&w=1200&q=85",
        description="A generous rental home in Old GRA, with multiple bedrooms and welcoming spaces for entertaining.",
        featured=True,
    ),
    Property(
        slug="ibadan-bodija-home",
        title="Room to grow in Bodija",
        city="Ibadan",
        country="Nigeria",
        neighborhood="Bodija",
        property_type="House",
        status="sale",
        price=Decimal("125000000"),
        currency="NGN",
        bedrooms=4,
        bathrooms=3,
        area_sqm=Decimal("260"),
        image_url="https://images.unsplash.com/photo-1600566753190-17f0baa2a6c3?auto=format&fit=crop&w=1200&q=85",
        description="A family-sized Bodija home with a practical layout, generous rooms and space to make your own.",
        featured=False,
    ),
    Property(
        slug="enugu-independence-layout-home",
        title="A fresh start in Enugu",
        city="Enugu",
        country="Nigeria",
        neighborhood="Independence Layout",
        property_type="Apartment",
        status="sale",
        price=Decimal("95000000"),
        currency="NGN",
        bedrooms=3,
        bathrooms=2,
        area_sqm=Decimal("155"),
        image_url="https://images.unsplash.com/photo-1600607687920-4e2a09cf159d?auto=format&fit=crop&w=1200&q=85",
        description="A comfortable apartment in Independence Layout with bright interiors and easy access to Enugu's city centre.",
        featured=False,
    ),
]


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/api/billing/plans")
def list_billing_plans():
    return [
        {
            "key": plan,
            "name": plan.title(),
            "price_eur_monthly": int(PLAN_PRICES[plan]),
            "active_listing_limit": PLAN_LIMITS[plan],
        }
        for plan in ("free", "pro", "agency")
    ]


def current_account(request: Request, db: Session) -> Account:
    account_id = request.session.get("account_id")
    if not isinstance(account_id, int):
        raise HTTPException(status_code=401, detail="Sign in to continue")
    account = db.query(Account).filter(Account.id == account_id).first()
    if (
        account is None
        or request.session.get("session_version") != account.session_version
    ):
        request.session.clear()
        raise HTTPException(status_code=401, detail="Sign in to continue")
    if not account.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Verify your email address before using your account",
        )
    return account


def _admin_emails() -> set[str]:
    return {
        email.strip().lower()
        for email in os.getenv("ADMIN_EMAILS", "").split(",")
        if email.strip()
    }


def _is_admin(account: Account) -> bool:
    return account.email.lower() in _admin_emails()


def _account_response(account: Account) -> AccountResponse:
    active_plan = (
        account.plan_key
        if account.plan_key in {"pro", "agency"}
        and account.subscription_status in {"active", "trialing"}
        else "free"
    )
    return AccountResponse(
        id=account.id,
        email=account.email,
        full_name=account.full_name,
        role=account.role,
        company=account.company,
        phone=account.phone,
        email_verified=account.email_verified,
        plan_key=active_plan,
        subscription_status=account.subscription_status,
        listing_limit=PLAN_LIMITS[active_plan],
        has_billing_profile=bool(account.stripe_customer_id),
        is_admin=_is_admin(account),
    )


def _require_admin(request: Request, db: Session) -> Account:
    account = current_account(request, db)
    if not _is_admin(account):
        raise HTTPException(status_code=403, detail="Administrator access required")
    return account


def _public_base_url(request: Request) -> str:
    configured = os.getenv("PUBLIC_BASE_URL")
    if configured:
        return configured.rstrip("/")
    if APP_ENV == "production":
        raise HTTPException(
            status_code=503, detail="PUBLIC_BASE_URL must be configured in production"
        )
    return str(request.base_url).rstrip("/")


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _issue_account_token(
    db: Session, account: Account, purpose: str, expires_in_seconds: int
) -> str:
    now = datetime.now(timezone.utc)
    db.query(AccountToken).filter(
        AccountToken.account_id == account.id,
        AccountToken.purpose == purpose,
    ).delete(synchronize_session=False)
    token = secrets.token_urlsafe(32)
    db.add(
        AccountToken(
            account_id=account.id,
            token_hash=_token_digest(token),
            purpose=purpose,
            expires_at=datetime.fromtimestamp(
                now.timestamp() + expires_in_seconds, tz=timezone.utc
            ),
        )
    )
    db.commit()
    return token


def _token_is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= datetime.now(timezone.utc)


def _send_account_link(
    recipient: str,
    full_name: str,
    subject: str,
    purpose: str,
    token: str,
    request: Request,
) -> None:
    path = "/register"
    query = f"verify={token}" if purpose == "verify_email" else f"reset={token}"
    link = f"{_public_base_url(request)}{path}?{query}"
    safe_name = html.escape(full_name)
    action = "Verify your email address" if purpose == "verify_email" else "Reset your password"
    message = (
        f"Hello {full_name},\n\n{action}: {link}\n\n"
        "This link expires soon and can only be used once. If you did not request it, "
        "you can ignore this email."
    )
    markup = (
        f"<p>Hello {safe_name},</p><p><a href=\"{html.escape(link, quote=True)}\">"
        f"{action}</a></p><p>This one-time link expires soon. If you did not request it, "
        "you can ignore this email.</p>"
    )
    try:
        send_account_email(recipient, subject, message, markup)
    except (OSError, RuntimeError, smtplib.SMTPException):
        LOGGER.exception("Could not deliver %s email", purpose)
        raise HTTPException(
            status_code=503,
            detail="Email delivery is temporarily unavailable; please try again later",
        )


def _listing_limit(account: Account) -> int | None:
    active_plan = (
        account.plan_key
        if account.plan_key in {"pro", "agency"}
        and account.subscription_status in {"active", "trialing"}
        else "free"
    )
    return PLAN_LIMITS[active_plan]


def _check_listing_capacity(db: Session, account: Account, property_record: Property | None = None) -> None:
    limit = _listing_limit(account)
    if limit is None:
        return
    active_count = db.query(Property.id).filter(
        Property.owner_id == account.id,
        Property.publication_status.in_(ACTIVE_LISTING_STATUSES),
    )
    if property_record is not None:
        active_count = active_count.filter(Property.id != property_record.id)
    if active_count.count() >= limit and (
        property_record is None
        or property_record.publication_status not in ACTIVE_LISTING_STATUSES
    ):
        raise HTTPException(
            status_code=403,
            detail=f"Your current plan allows {limit} active listings. Upgrade your plan or archive a listing.",
        )


def _require_stripe() -> str:
    key = os.getenv("STRIPE_SECRET_KEY")
    if not key:
        raise HTTPException(status_code=503, detail="Billing is not configured")
    stripe.api_key = key
    return key


@app.post("/api/accounts/register", status_code=202)
def register_account(
    payload: AccountRegistration,
    request: Request,
    db: Session = Depends(get_db),
):
    if not payload.terms_accepted:
        raise HTTPException(status_code=422, detail="Please accept the terms to register")

    account = Account(
        email=str(payload.email).lower(),
        full_name=payload.full_name,
        password_hash=PASSWORD_HASHER.hash(payload.password),
        role=payload.role,
        company=payload.company or None,
        phone=payload.phone or None,
        terms_accepted_at=datetime.now(timezone.utc),
        email_verified=False,
        plan_key="free",
        subscription_status="inactive",
    )
    db.add(account)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    db.refresh(account)
    token = _issue_account_token(db, account, "verify_email", 60 * 60 * 24)
    _send_account_link(
        account.email,
        account.full_name,
        "Verify your Janora email",
        "verify_email",
        token,
        request,
    )
    return {
        "message": "Account created. Check your email for a verification link before signing in."
    }


@app.post("/api/accounts/verify-email")
def verify_account_email(
    payload: TokenRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    token = (
        db.query(AccountToken)
        .filter(
            AccountToken.token_hash == _token_digest(payload.token),
            AccountToken.purpose == "verify_email",
            AccountToken.used_at.is_(None),
        )
        .first()
    )
    if token is None or _token_is_expired(token.expires_at):
        raise HTTPException(status_code=400, detail="This verification link is invalid or expired")
    token.used_at = datetime.now(timezone.utc)
    token.account.email_verified = True
    db.commit()
    request.session.clear()
    request.session["account_id"] = token.account_id
    request.session["session_version"] = token.account.session_version
    return {"message": "Your email is verified.", "account": _account_response(token.account)}


@app.post("/api/accounts/resend-verification", status_code=202)
def resend_verification(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    account = (
        db.query(Account)
        .filter(func.lower(Account.email) == str(payload.email).lower())
        .first()
    )
    if account is not None and not account.email_verified:
        token = _issue_account_token(db, account, "verify_email", 60 * 60 * 24)
        _send_account_link(
            account.email,
            account.full_name,
            "Verify your Janora email",
            "verify_email",
            token,
            request,
        )
    return {"message": "If that account needs verification, an email has been sent."}


@app.post("/api/accounts/password-reset", status_code=202)
def request_password_reset(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    account = (
        db.query(Account)
        .filter(func.lower(Account.email) == str(payload.email).lower())
        .first()
    )
    if account is not None and account.email_verified:
        token = _issue_account_token(db, account, "reset_password", 60 * 30)
        _send_account_link(
            account.email,
            account.full_name,
            "Reset your Janora password",
            "reset_password",
            token,
            request,
        )
    return {"message": "If a verified account exists, a password reset email has been sent."}


@app.post("/api/accounts/password-reset/complete")
def complete_password_reset(
    payload: PasswordResetComplete,
    request: Request,
    db: Session = Depends(get_db),
):
    token = (
        db.query(AccountToken)
        .filter(
            AccountToken.token_hash == _token_digest(payload.token),
            AccountToken.purpose == "reset_password",
            AccountToken.used_at.is_(None),
        )
        .first()
    )
    if token is None or _token_is_expired(token.expires_at):
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired")
    token.used_at = datetime.now(timezone.utc)
    token.account.password_hash = PASSWORD_HASHER.hash(payload.password)
    token.account.session_version += 1
    db.query(AccountToken).filter(
        AccountToken.account_id == token.account_id,
        AccountToken.used_at.is_(None),
    ).update(
        {"used_at": datetime.now(timezone.utc)}, synchronize_session=False
    )
    db.commit()
    request.session.clear()
    return {"message": "Your password has been updated. Sign in with your new password."}


@app.post("/api/accounts/login", response_model=AccountResponse)
def login_account(payload: AccountLogin, request: Request, db: Session = Depends(get_db)):
    account = (
        db.query(Account)
        .filter(func.lower(Account.email) == str(payload.email).lower())
        .first()
    )
    if account is None:
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    try:
        PASSWORD_HASHER.verify(account.password_hash, payload.password)
    except (VerifyMismatchError, InvalidHashError):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    if not account.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Verify your email before signing in. You can request a new verification email.",
        )
    if PASSWORD_HASHER.check_needs_rehash(account.password_hash):
        account.password_hash = PASSWORD_HASHER.hash(payload.password)
        db.commit()
    request.session.clear()
    request.session["account_id"] = account.id
    request.session["session_version"] = account.session_version
    return _account_response(account)


@app.post("/api/accounts/logout")
def logout_account(request: Request):
    request.session.clear()
    return {"message": "Signed out"}


@app.get("/api/accounts/me", response_model=AccountResponse)
def get_current_account(request: Request, db: Session = Depends(get_db)):
    return _account_response(current_account(request, db))


@app.post("/api/billing/checkout")
def create_billing_checkout(
    payload: BillingPlanRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    account = current_account(request, db)
    _require_stripe()
    if account.stripe_subscription_id and account.subscription_status not in {
        "canceled",
        "incomplete_expired",
    }:
        raise HTTPException(
            status_code=409,
            detail="You already have a subscription. Use Manage billing to change it.",
        )
    price_id = os.getenv(f"STRIPE_PRICE_{payload.plan.upper()}")
    if not price_id:
        raise HTTPException(
            status_code=503,
            detail=f"Stripe price for the {payload.plan.title()} plan is not configured",
        )
    base_url = _public_base_url(request)
    checkout_options = {
        "mode": "subscription",
        "line_items": [{"price": price_id, "quantity": 1}],
        "success_url": f"{base_url}/register?billing=success",
        "cancel_url": f"{base_url}/register?billing=cancelled",
        "client_reference_id": str(account.id),
        "metadata": {"account_id": str(account.id), "plan": payload.plan},
        "subscription_data": {
            "metadata": {"account_id": str(account.id), "plan": payload.plan}
        },
    }
    if account.stripe_customer_id:
        checkout_options["customer"] = account.stripe_customer_id
    else:
        checkout_options["customer_email"] = account.email
    try:
        session = stripe.checkout.Session.create(**checkout_options)
    except stripe.StripeError:
        LOGGER.exception("Could not create Stripe checkout session")
        raise HTTPException(status_code=502, detail="Unable to start secure checkout")
    if not session.url:
        raise HTTPException(status_code=502, detail="Stripe did not return a checkout URL")
    return {"checkout_url": session.url}


@app.post("/api/billing/portal")
def create_billing_portal(
    request: Request,
    db: Session = Depends(get_db),
):
    account = current_account(request, db)
    _require_stripe()
    if not account.stripe_customer_id:
        raise HTTPException(
            status_code=409, detail="No billing profile exists for this account yet"
        )
    try:
        session = stripe.billing_portal.Session.create(
            customer=account.stripe_customer_id,
            return_url=f"{_public_base_url(request)}/register",
        )
    except stripe.StripeError:
        LOGGER.exception("Could not create Stripe billing portal session")
        raise HTTPException(status_code=502, detail="Unable to open billing settings")
    return {"portal_url": session.url}


def _process_stripe_event(event: dict, db: Session) -> None:
    event_type = event["type"]
    data = event["data"]["object"]
    event_id = event["id"]
    if db.query(BillingWebhookEvent.event_id).filter_by(event_id=event_id).first():
        return

    account = None
    if event_type == "checkout.session.completed":
        if data.get("mode") == "subscription":
            metadata = data.get("metadata") or {}
            account_id = data.get("client_reference_id") or metadata.get("account_id")
            account = db.query(Account).filter_by(id=int(account_id)).first() if account_id else None
            if account is not None:
                account.stripe_customer_id = data.get("customer")
                account.stripe_subscription_id = data.get("subscription")
                account.plan_key = metadata.get("plan", "free")
                account.subscription_status = "incomplete"
    elif event_type in {
        "customer.subscription.created",
        "customer.subscription.updated",
        "customer.subscription.deleted",
    }:
        metadata = data.get("metadata") or {}
        account_id = metadata.get("account_id")
        customer_id = data.get("customer")
        account = (
            db.query(Account).filter_by(id=int(account_id)).first()
            if account_id
            else db.query(Account).filter_by(stripe_customer_id=customer_id).first()
        )
        if account is not None:
            status = data.get("status", "inactive")
            price_id = None
            items = data.get("items", {}).get("data", [])
            if items:
                price_id = items[0].get("price", {}).get("id")
            configured_plans = {
                os.getenv("STRIPE_PRICE_PRO"): "pro",
                os.getenv("STRIPE_PRICE_AGENCY"): "agency",
            }
            plan = configured_plans.get(price_id) if price_id else None
            plan = plan or metadata.get("plan", "free")
            if event_type == "customer.subscription.deleted" or status in {
                "canceled",
                "unpaid",
                "incomplete_expired",
            }:
                account.plan_key = "free"
                account.subscription_status = "canceled"
                account.stripe_subscription_id = None
            else:
                account.plan_key = plan if plan in {"pro", "agency"} else "free"
                account.subscription_status = status
                account.stripe_subscription_id = data.get("id")
                account.stripe_customer_id = customer_id
    elif event_type in {"invoice.paid", "invoice.payment_failed"}:
        customer_id = data.get("customer")
        account = db.query(Account).filter_by(stripe_customer_id=customer_id).first()
        if account is not None and account.plan_key in {"pro", "agency"}:
            account.subscription_status = (
                "active" if event_type == "invoice.paid" else "past_due"
            )

    db.add(BillingWebhookEvent(event_id=event_id, event_type=event_type))
    db.commit()


@app.post("/api/billing/webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(default="", alias="Stripe-Signature"),
    db: Session = Depends(get_db),
):
    webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET")
    if not webhook_secret:
        raise HTTPException(status_code=503, detail="Stripe webhook is not configured")
    raw_body = await request.body()
    try:
        event = stripe.Webhook.construct_event(
            raw_body, stripe_signature, webhook_secret
        )
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(status_code=400, detail="Invalid Stripe webhook signature")
    try:
        _process_stripe_event(event, db)
    except (AttributeError, KeyError, TypeError, ValueError, IntegrityError):
        db.rollback()
        LOGGER.exception("Could not process Stripe event %s", event.get("id"))
        raise HTTPException(status_code=400, detail="Invalid Stripe event data")
    return {"received": True}


@app.get("/api/properties", response_model=list[PropertyResponse])
def list_properties(
    city: str | None = Query(default=None, max_length=80),
    property_type: str | None = Query(default=None, max_length=40),
    status: str | None = Query(default=None, pattern="^(sale|rent)$"),
    currency: str | None = Query(default=None, pattern="^[A-Z]{3}$"),
    min_price: Decimal | None = Query(default=None, gt=0),
    max_price: Decimal | None = Query(default=None, gt=0),
    min_bedrooms: int | None = Query(default=None, ge=0, le=50),
    keyword: str | None = Query(default=None, max_length=120),
    property_ref: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
):
    if (min_price is not None or max_price is not None) and currency is None:
        raise HTTPException(
            status_code=422,
            detail="Choose a currency when filtering by price",
        )
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=422,
            detail="Minimum price must not exceed maximum price",
        )
    query = db.query(Property).filter(Property.publication_status == "published")
    if status:
        query = query.filter(Property.status == status)
    if currency:
        query = query.filter(Property.currency == currency)
    if city:
        query = query.filter(func.lower(Property.city) == city.strip().lower())
    if property_type:
        query = query.filter(
            func.lower(Property.property_type) == property_type.strip().lower()
        )
    if min_price is not None:
        query = query.filter(Property.price >= min_price)
    if max_price is not None:
        query = query.filter(Property.price <= max_price)
    if min_bedrooms is not None:
        query = query.filter(Property.bedrooms >= min_bedrooms)
    if keyword:
        escaped_keyword = (
            keyword.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        if escaped_keyword:
            pattern = f"%{escaped_keyword}%"
            query = query.filter(
                or_(
                    Property.title.ilike(pattern, escape="\\"),
                    Property.city.ilike(pattern, escape="\\"),
                    Property.neighborhood.ilike(pattern, escape="\\"),
                    Property.description.ilike(pattern, escape="\\"),
                )
            )
    if property_ref:
        reference = property_ref.strip()
        if reference:
            reference_filter = [func.lower(Property.slug) == reference.lower()]
            if reference.isdecimal() and len(reference) <= 18:
                reference_filter.append(Property.id == int(reference))
            query = query.filter(or_(*reference_filter))
    return (
        query.order_by(Property.featured.desc(), Property.created_at.desc())
        .limit(60)
        .all()
    )


@app.get("/api/properties/{slug}", response_model=PropertyResponse)
def get_property(slug: str, db: Session = Depends(get_db)):
    property_record = (
        db.query(Property)
        .filter(
            Property.slug == slug,
            Property.publication_status == "published",
        )
        .first()
    )
    if property_record is None:
        raise HTTPException(status_code=404, detail="Property not found")
    return property_record


@app.get("/api/my/properties", response_model=list[ManagedPropertyResponse])
def list_my_properties(request: Request, db: Session = Depends(get_db)):
    account = current_account(request, db)
    return (
        db.query(Property)
        .filter(Property.owner_id == account.id)
        .order_by(Property.created_at.desc())
        .limit(100)
        .all()
    )


@app.get("/api/admin/properties", response_model=list[PropertyResponse])
def list_moderation_queue(
    request: Request,
    status: str = Query(default="pending_review", pattern="^(pending_review|published|suspended|rejected)$"),
    db: Session = Depends(get_db),
):
    _require_admin(request, db)
    return (
        db.query(Property)
        .filter(Property.publication_status == status)
        .order_by(Property.created_at.asc())
        .limit(200)
        .all()
    )


@app.post("/api/admin/properties/{property_id}/moderate", response_model=PropertyResponse)
def moderate_property(
    property_id: int,
    payload: ModerationAction,
    request: Request,
    db: Session = Depends(get_db),
):
    administrator = _require_admin(request, db)
    property_record = db.query(Property).filter_by(id=property_id).first()
    if property_record is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    if payload.action == "approve":
        property_record.publication_status = "published"
    elif payload.action == "reject":
        property_record.publication_status = "rejected"
    else:
        property_record.publication_status = "suspended"
    property_record.moderation_note = payload.note
    property_record.reviewed_at = datetime.now(timezone.utc)
    property_record.reviewed_by = administrator.id
    db.commit()
    db.refresh(property_record)
    return property_record


@app.get("/api/admin/reports")
def list_listing_reports(
    request: Request,
    status: str = Query(default="open", pattern="^(open|resolved|dismissed)$"),
    db: Session = Depends(get_db),
):
    _require_admin(request, db)
    reports = (
        db.query(ListingReport)
        .filter(ListingReport.status == status)
        .order_by(ListingReport.created_at.asc())
        .limit(200)
        .all()
    )
    return [
        {
            "id": report.id,
            "property_id": report.property_id,
            "property_title": report.property.title,
            "reason": report.reason,
            "details": report.details,
            "status": report.status,
            "reporter_email": report.reporter.email,
            "created_at": report.created_at,
        }
        for report in reports
    ]


@app.post("/api/admin/reports/{report_id}/review")
def review_listing_report(
    report_id: int,
    payload: ReportReview,
    request: Request,
    db: Session = Depends(get_db),
):
    administrator = _require_admin(request, db)
    report = db.query(ListingReport).filter_by(id=report_id).first()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    report.status = payload.status
    report.reviewer_id = administrator.id
    report.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": f"Report marked {payload.status}."}


@app.post("/api/properties/{property_id}/reports", status_code=201)
def report_listing(
    property_id: int,
    payload: ListingReportCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    account = current_account(request, db)
    property_record = (
        db.query(Property)
        .filter_by(id=property_id, publication_status="published")
        .first()
    )
    if property_record is None:
        raise HTTPException(status_code=404, detail="Property not found")
    if property_record.owner_id == account.id:
        raise HTTPException(status_code=409, detail="You cannot report your own listing")
    report = ListingReport(
        property_id=property_id,
        reporter_id=account.id,
        reason=payload.reason,
        details=payload.details.strip(),
    )
    db.add(report)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="You have already reported this listing"
        )
    return {"message": "Thank you. Our moderation team will review this listing."}


@app.post("/api/my/media", status_code=201)
async def upload_property_image(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    current_account(request, db)
    image = await file.read(8 * 1024 * 1024 + 1)
    if len(image) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image must be 8 MB or smaller")

    if image.startswith(b"\xff\xd8\xff"):
        extension = "jpg"
    elif image.startswith(b"\x89PNG\r\n\x1a\n"):
        extension = "png"
    elif image.startswith(b"RIFF") and image[8:12] == b"WEBP":
        extension = "webp"
    else:
        raise HTTPException(
            status_code=415, detail="Upload a valid JPEG, PNG, or WebP image"
        )

    filename = f"{uuid.uuid4().hex}.{extension}"
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    (MEDIA_DIR / filename).write_bytes(image)
    return {"image_url": f"/media/{filename}"}


@app.post("/api/my/properties", response_model=ManagedPropertyResponse, status_code=201)
def create_property(
    payload: PropertyInput,
    request: Request,
    db: Session = Depends(get_db),
):
    account = current_account(request, db)
    _check_listing_capacity(db, account)
    title_slug = re.sub(r"[^a-z0-9]+", "-", payload.title.lower()).strip("-")[:70]
    property_record = Property(
        **payload.model_dump(),
        owner_id=account.id,
        slug=f"{title_slug or 'home'}-{uuid.uuid4().hex[:8]}",
        publication_status="pending_review",
    )
    db.add(property_record)
    db.commit()
    db.refresh(property_record)
    return property_record


@app.put("/api/my/properties/{property_id}", response_model=ManagedPropertyResponse)
def update_property(
    property_id: int,
    payload: PropertyInput,
    request: Request,
    db: Session = Depends(get_db),
):
    account = current_account(request, db)
    property_record = (
        db.query(Property)
        .filter(Property.id == property_id, Property.owner_id == account.id)
        .first()
    )
    if property_record is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    _check_listing_capacity(db, account, property_record)
    for field, value in payload.model_dump().items():
        setattr(property_record, field, value)
    property_record.publication_status = "pending_review"
    property_record.moderation_note = None
    property_record.reviewed_at = None
    property_record.reviewed_by = None
    db.commit()
    db.refresh(property_record)
    return property_record


@app.delete("/api/my/properties/{property_id}", status_code=204)
def archive_property(
    property_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    account = current_account(request, db)
    property_record = (
        db.query(Property)
        .filter(Property.id == property_id, Property.owner_id == account.id)
        .first()
    )
    if property_record is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    property_record.publication_status = "archived"
    db.commit()


@app.post("/api/inquiries", status_code=201)
def create_inquiry(payload: InquiryCreate, db: Session = Depends(get_db)):
    if not payload.consent_to_contact:
        raise HTTPException(status_code=422, detail="Consent to be contacted is required")
    property_record = (
        db.query(Property)
        .filter(
            Property.id == payload.property_id,
            Property.publication_status == "published",
        )
        .first()
    )
    if property_record is None:
        raise HTTPException(status_code=404, detail="Property not found")
    inquiry = Inquiry(
        property_id=payload.property_id,
        full_name=payload.full_name.strip(),
        email=str(payload.email).lower(),
        message=payload.message.strip(),
        consent_to_contact=True,
    )
    db.add(inquiry)
    db.commit()
    return {"message": "Thank you. Our team will be in touch shortly."}


@app.get("/styles.css", include_in_schema=False)
def stylesheet():
    return FileResponse(ROOT_DIR / "styles.css", media_type="text/css")


@app.get("/app.js", include_in_schema=False)
def app_script():
    return FileResponse(ROOT_DIR / "app.js", media_type="text/javascript")


@app.get("/site.js", include_in_schema=False)
def site_script():
    return FileResponse(ROOT_DIR / "site.js", media_type="text/javascript")


@app.get("/media/{filename}", include_in_schema=False)
def get_uploaded_image(filename: str):
    if not re.fullmatch(r"[a-f0-9]{32}\.(jpg|png|webp)", filename):
        raise HTTPException(status_code=404, detail="Image not found")
    path = MEDIA_DIR / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(path, headers={"X-Content-Type-Options": "nosniff"})


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT_DIR / "index.html")


@app.get("/discover", include_in_schema=False)
def discover_page():
    return FileResponse(ROOT_DIR / "discover.html")


@app.get("/about", include_in_schema=False)
def about_page():
    return FileResponse(ROOT_DIR / "about.html")


@app.get("/contact", include_in_schema=False)
def contact_page():
    return FileResponse(ROOT_DIR / "contact.html")


@app.get("/register", include_in_schema=False)
def register_page():
    return FileResponse(ROOT_DIR / "register.html")
