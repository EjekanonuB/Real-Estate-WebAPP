import os
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, text
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.database import Base, SessionLocal, engine, get_db
from app.models import Inquiry, Property
from app.schemas import InquiryCreate, PropertyResponse


STATIC_DIR = Path(__file__).parent / "static"
DATABASE_URL_IS_SQLITE = os.getenv(
    "DATABASE_URL", "sqlite:///./janora.db"
).startswith("sqlite")
app = FastAPI(title="Janora Real Estate", docs_url=None, redoc_url=None)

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
        Base.metadata.create_all(bind=engine)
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


@app.get("/api/properties", response_model=list[PropertyResponse])
def list_properties(
    city: str | None = Query(default=None, max_length=80),
    property_type: str | None = Query(default=None, max_length=40),
    max_price: Decimal | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    query = db.query(Property).filter(Property.status == "sale")
    if city:
        query = query.filter(func.lower(Property.city) == city.strip().lower())
    if property_type:
        query = query.filter(func.lower(Property.property_type) == property_type.strip().lower())
    if max_price:
        query = query.filter(Property.price <= max_price)
    return query.order_by(Property.featured.desc(), Property.created_at.desc()).limit(60).all()


@app.get("/api/properties/{slug}", response_model=PropertyResponse)
def get_property(slug: str, db: Session = Depends(get_db)):
    property_record = db.query(Property).filter(Property.slug == slug).first()
    if property_record is None:
        raise HTTPException(status_code=404, detail="Property not found")
    return property_record


@app.post("/api/inquiries", status_code=201)
def create_inquiry(payload: InquiryCreate, db: Session = Depends(get_db)):
    if not payload.consent_to_contact:
        raise HTTPException(status_code=422, detail="Consent to be contacted is required")
    property_record = db.query(Property).filter(Property.id == payload.property_id).first()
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


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/styles.css", include_in_schema=False)
def stylesheet():
    return FileResponse(STATIC_DIR / "styles.css", media_type="text/css")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")
