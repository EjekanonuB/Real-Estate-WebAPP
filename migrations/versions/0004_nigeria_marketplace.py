"""Move the demo property collection to Nigerian cities and NGN.

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa


revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


PROPERTY_UPDATES = [
    (
        "lisbon-casa-alfama",
        {
            "slug": "jos-rayfield-residence",
            "title": "A hillside home in Rayfield",
            "city": "Jos",
            "country": "Nigeria",
            "neighborhood": "Rayfield",
            "property_type": "House",
            "status": "sale",
            "price": "85000000",
            "currency": "NGN",
            "bedrooms": 4,
            "bathrooms": 3,
            "area_sqm": "245",
            "description": "A spacious family home in Rayfield, with generous living areas and room to enjoy Jos's cooler highland climate.",
        },
        {
            "slug": "lisbon-casa-alfama",
            "title": "A quieter kind of Lisbon",
            "city": "Lisbon",
            "country": "Portugal",
            "neighborhood": "Alfama",
            "property_type": "Apartment",
            "status": "sale",
            "price": "685000",
            "currency": "EUR",
            "bedrooms": 3,
            "bathrooms": 2,
            "area_sqm": "142",
            "description": "A light-filled home above the old town, where thoughtful restoration meets the rhythm of the city.",
        },
    ),
    (
        "amsterdam-canal-residence",
        {
            "slug": "lagos-ikoyi-residence",
            "title": "A calm retreat in Ikoyi",
            "city": "Lagos",
            "country": "Nigeria",
            "neighborhood": "Ikoyi",
            "property_type": "Townhouse",
            "status": "sale",
            "price": "850000000",
            "currency": "NGN",
            "bedrooms": 4,
            "bathrooms": 3,
            "area_sqm": "320",
            "description": "A well-proportioned townhouse in Ikoyi with bright interiors, a private outdoor space and room for family life.",
        },
        {
            "slug": "amsterdam-canal-residence",
            "title": "Life beside the canal",
            "city": "Amsterdam",
            "country": "Netherlands",
            "neighborhood": "Jordaan",
            "property_type": "Townhouse",
            "status": "sale",
            "price": "1495000",
            "currency": "EUR",
            "bedrooms": 4,
            "bathrooms": 3,
            "area_sqm": "218",
            "description": "A beautifully considered canal-side townhouse with original detailing and a private roof terrace.",
        },
    ),
    (
        "barcelona-casa-brisa",
        {
            "slug": "abuja-maitama-apartment",
            "title": "Light-filled living in Maitama",
            "city": "Abuja",
            "country": "Nigeria",
            "neighborhood": "Maitama",
            "property_type": "Apartment",
            "status": "sale",
            "price": "385000000",
            "currency": "NGN",
            "bedrooms": 3,
            "bathrooms": 2,
            "area_sqm": "210",
            "description": "A contemporary Maitama apartment with an open-plan living area, comfortable bedrooms and convenient city access.",
        },
        {
            "slug": "barcelona-casa-brisa",
            "title": "Casa Brisa",
            "city": "Barcelona",
            "country": "Spain",
            "neighborhood": "Eixample",
            "property_type": "Apartment",
            "status": "sale",
            "price": "925000",
            "currency": "EUR",
            "bedrooms": 3,
            "bathrooms": 2,
            "area_sqm": "176",
            "description": "Modernist character, restored with care. A calm, generous apartment in the heart of Eixample.",
        },
    ),
    (
        "paris-rue-des-archives",
        {
            "slug": "port-harcourt-gra-home",
            "title": "A welcoming home in GRA",
            "city": "Port Harcourt",
            "country": "Nigeria",
            "neighborhood": "Old GRA",
            "property_type": "House",
            "status": "rent",
            "price": "18000000",
            "currency": "NGN",
            "bedrooms": 4,
            "bathrooms": 4,
            "area_sqm": "280",
            "description": "A generous rental home in Old GRA, with multiple bedrooms and welcoming spaces for entertaining.",
        },
        {
            "slug": "paris-rue-des-archives",
            "title": "An address to keep",
            "city": "Paris",
            "country": "France",
            "neighborhood": "Le Marais",
            "property_type": "Apartment",
            "status": "sale",
            "price": "1180000",
            "currency": "EUR",
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqm": "108",
            "description": "A rare Marais residence with high ceilings, warm oak floors and the best of Paris on your doorstep.",
        },
    ),
    (
        "copenhagen-nordhavn-light",
        {
            "slug": "ibadan-bodija-home",
            "title": "Room to grow in Bodija",
            "city": "Ibadan",
            "country": "Nigeria",
            "neighborhood": "Bodija",
            "property_type": "House",
            "status": "sale",
            "price": "125000000",
            "currency": "NGN",
            "bedrooms": 4,
            "bathrooms": 3,
            "area_sqm": "260",
            "description": "A family-sized Bodija home with a practical layout, generous rooms and space to make your own.",
        },
        {
            "slug": "copenhagen-nordhavn-light",
            "title": "Room to breathe",
            "city": "Copenhagen",
            "country": "Denmark",
            "neighborhood": "Nordhavn",
            "property_type": "Penthouse",
            "status": "sale",
            "price": "11200000",
            "currency": "DKK",
            "bedrooms": 3,
            "bathrooms": 2,
            "area_sqm": "156",
            "description": "A bright, contemporary home above the harbor, with open skies and a private south-facing terrace.",
        },
    ),
    (
        "berlin-altbau-charlottenburg",
        {
            "slug": "enugu-independence-layout-home",
            "title": "A fresh start in Enugu",
            "city": "Enugu",
            "country": "Nigeria",
            "neighborhood": "Independence Layout",
            "property_type": "Apartment",
            "status": "sale",
            "price": "95000000",
            "currency": "NGN",
            "bedrooms": 3,
            "bathrooms": 2,
            "area_sqm": "155",
            "description": "A comfortable apartment in Independence Layout with bright interiors and easy access to Enugu's city centre.",
        },
        {
            "slug": "berlin-altbau-charlottenburg",
            "title": "A softer side of Berlin",
            "city": "Berlin",
            "country": "Germany",
            "neighborhood": "Charlottenburg",
            "property_type": "Apartment",
            "status": "sale",
            "price": "795000",
            "currency": "EUR",
            "bedrooms": 3,
            "bathrooms": 2,
            "area_sqm": "132",
            "description": "A generous Altbau apartment with original proportions and a quietly refined contemporary finish.",
        },
    ),
]


def _update_properties(updates):
    connection = op.get_bind()
    statement = sa.text(
        "UPDATE properties SET slug = :slug, title = :title, city = :city, "
        "country = :country, neighborhood = :neighborhood, "
        "property_type = :property_type, status = :status, price = :price, "
        "currency = :currency, bedrooms = :bedrooms, bathrooms = :bathrooms, "
        "area_sqm = :area_sqm, description = :description "
        "WHERE slug = :source_slug AND owner_id IS NULL"
    )
    for source_slug, target in updates:
        values = dict(target)
        values["source_slug"] = source_slug
        connection.execute(statement, values)


def upgrade():
    _update_properties(
        [(old_slug, new) for old_slug, new, _old in PROPERTY_UPDATES]
    )


def downgrade():
    _update_properties(
        [(new["slug"], old) for _old_slug, new, old in PROPERTY_UPDATES]
    )
