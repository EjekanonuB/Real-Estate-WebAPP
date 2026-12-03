import os
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.database import SessionLocal, get_db
from app.models import Account, Inquiry, Property
from app.schemas import (
    AccountLogin,
    AccountRegistration,
    AccountResponse,
    InquiryCreate,
    PropertyInput,
    PropertyResponse,
)


ROOT_DIR = Path(__file__).resolve().parent.parent
MEDIA_DIR = Path(os.getenv("MEDIA_DIR", str(ROOT_DIR / "media"))).resolve()
PASSWORD_HASHER = PasswordHasher()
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
        slug="lisbon-casa-alfama",
        title="A quieter kind of Lisbon",
        city="Lisbon",
        country="Portugal",
        neighborhood="Alfama",
        property_type="Apartment",
        status="sale",
        price=Decimal("685000"),
        currency="EUR",
        bedrooms=3,
        bathrooms=2,
        area_sqm=Decimal("142"),
        image_url="https://images.unsplash.com/photo-1600210492486-724fe5c67fb0?auto=format&fit=crop&w=1200&q=85",
        description="A light-filled home above the old town, where thoughtful restoration meets the rhythm of the city.",
        featured=True,
    ),
    Property(
        slug="amsterdam-canal-residence",
        title="Life beside the canal",
        city="Amsterdam",
        country="Netherlands",
        neighborhood="Jordaan",
        property_type="Townhouse",
        status="sale",
        price=Decimal("1495000"),
        currency="EUR",
        bedrooms=4,
        bathrooms=3,
        area_sqm=Decimal("218"),
        image_url="https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=1200&q=85",
        description="A beautifully considered canal-side townhouse with original detailing and a private roof terrace.",
        featured=True,
    ),
    Property(
        slug="barcelona-casa-brisa",
        title="Casa Brisa",
        city="Barcelona",
        country="Spain",
        neighborhood="Eixample",
        property_type="Apartment",
        status="sale",
        price=Decimal("925000"),
        currency="EUR",
        bedrooms=3,
        bathrooms=2,
        area_sqm=Decimal("176"),
        image_url="https://images.unsplash.com/photo-1600566753086-00f18fb6b3ea?auto=format&fit=crop&w=1200&q=85",
        description="Modernist character, restored with care. A calm, generous apartment in the heart of Eixample.",
        featured=False,
    ),
    Property(
        slug="paris-rue-des-archives",
        title="An address to keep",
        city="Paris",
        country="France",
        neighborhood="Le Marais",
        property_type="Apartment",
        status="sale",
        price=Decimal("1180000"),
        currency="EUR",
        bedrooms=2,
        bathrooms=2,
        area_sqm=Decimal("108"),
        image_url="https://images.unsplash.com/photo-1600607687920-4e2a09cf159d?auto=format&fit=crop&w=1200&q=85",
        description="A rare Marais residence with high ceilings, warm oak floors and the best of Paris on your doorstep.",
        featured=True,
    ),
    Property(
        slug="copenhagen-nordhavn-light",
        title="Room to breathe",
        city="Copenhagen",
        country="Denmark",
        neighborhood="Nordhavn",
        property_type="Penthouse",
        status="sale",
        price=Decimal("11200000"),
        currency="DKK",
        bedrooms=3,
        bathrooms=2,
        area_sqm=Decimal("156"),
        image_url="https://images.unsplash.com/photo-1600566753190-17f0baa2a6c3?auto=format&fit=crop&w=1200&q=85",
        description="A bright, contemporary home above the harbor, with open skies and a private south-facing terrace.",
        featured=False,
    ),
    Property(
        slug="berlin-altbau-charlottenburg",
        title="A softer side of Berlin",
        city="Berlin",
        country="Germany",
        neighborhood="Charlottenburg",
        property_type="Apartment",
        status="sale",
        price=Decimal("795000"),
        currency="EUR",
        bedrooms=3,
        bathrooms=2,
        area_sqm=Decimal("132"),
        image_url="https://images.unsplash.com/photo-1600607687920-4e2a09cf159d?auto=format&fit=crop&w=1200&q=85",
        description="A generous Altbau apartment with original proportions and a quietly refined contemporary finish.",
        featured=False,
    ),
]


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


def current_account(request: Request, db: Session) -> Account:
    account_id = request.session.get("account_id")
    if not isinstance(account_id, int):
        raise HTTPException(status_code=401, detail="Sign in to continue")
    account = db.query(Account).filter(Account.id == account_id).first()
    if account is None:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Sign in to continue")
    return account


@app.post("/api/accounts/register", response_model=AccountResponse, status_code=201)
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
    )
    db.add(account)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    db.refresh(account)
    request.session.clear()
    request.session["account_id"] = account.id
    return account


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
    if PASSWORD_HASHER.check_needs_rehash(account.password_hash):
        account.password_hash = PASSWORD_HASHER.hash(payload.password)
        db.commit()
    request.session.clear()
    request.session["account_id"] = account.id
    return account


@app.post("/api/accounts/logout")
def logout_account(request: Request):
    request.session.clear()
    return {"message": "Signed out"}


@app.get("/api/accounts/me", response_model=AccountResponse)
def get_current_account(request: Request, db: Session = Depends(get_db)):
    return current_account(request, db)


@app.get("/api/properties", response_model=list[PropertyResponse])
def list_properties(
    city: str | None = Query(default=None, max_length=80),
    property_type: str | None = Query(default=None, max_length=40),
    status: str | None = Query(default=None, pattern="^(sale|rent)$"),
    max_price: Decimal | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    query = db.query(Property).filter(Property.publication_status == "published")
    if status:
        query = query.filter(Property.status == status)
    if city:
        query = query.filter(func.lower(Property.city) == city.strip().lower())
    if property_type:
        query = query.filter(
            func.lower(Property.property_type) == property_type.strip().lower()
        )
    if max_price:
        query = query.filter(Property.price <= max_price)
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


@app.get("/api/my/properties", response_model=list[PropertyResponse])
def list_my_properties(request: Request, db: Session = Depends(get_db)):
    account = current_account(request, db)
    return (
        db.query(Property)
        .filter(Property.owner_id == account.id)
        .order_by(Property.created_at.desc())
        .limit(100)
        .all()
    )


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


@app.post("/api/my/properties", response_model=PropertyResponse, status_code=201)
def create_property(
    payload: PropertyInput,
    request: Request,
    db: Session = Depends(get_db),
):
    account = current_account(request, db)
    title_slug = re.sub(r"[^a-z0-9]+", "-", payload.title.lower()).strip("-")[:70]
    property_record = Property(
        **payload.model_dump(),
        owner_id=account.id,
        slug=f"{title_slug or 'home'}-{uuid.uuid4().hex[:8]}",
        publication_status="published",
    )
    db.add(property_record)
    db.commit()
    db.refresh(property_record)
    return property_record


@app.put("/api/my/properties/{property_id}", response_model=PropertyResponse)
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
    for field, value in payload.model_dump().items():
        setattr(property_record, field, value)
    property_record.publication_status = "published"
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
