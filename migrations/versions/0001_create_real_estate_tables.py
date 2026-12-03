"""Create property and inquiry tables.

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "properties",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("country", sa.String(length=80), nullable=False),
        sa.Column("neighborhood", sa.String(length=100), nullable=False),
        sa.Column("property_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("bedrooms", sa.Integer(), nullable=False),
        sa.Column("bathrooms", sa.Integer(), nullable=False),
        sa.Column("area_sqm", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("image_url", sa.String(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("featured", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("price > 0", name="ck_properties_price_positive"),
        sa.CheckConstraint("bedrooms >= 0", name="ck_properties_bedrooms_nonnegative"),
        sa.CheckConstraint("area_sqm > 0", name="ck_properties_area_positive"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(
        "ix_properties_status_city",
        "properties",
        ["status", sa.text("lower(city)")],
        unique=False,
    )
    op.create_index(
        "ix_properties_status_type",
        "properties",
        ["status", sa.text("lower(property_type)")],
        unique=False,
    )
    op.create_index(
        "ix_properties_status_price", "properties", ["status", "price"], unique=False
    )
    op.create_index(
        "ix_properties_status_featured_created",
        "properties",
        ["status", sa.text("featured DESC"), sa.text("created_at DESC")],
        unique=False,
    )
    op.create_table(
        "inquiries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("property_id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("consent_to_contact", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(full_name) BETWEEN 2 AND 120", name="ck_inquiries_name_length"
        ),
        sa.CheckConstraint(
            "length(message) BETWEEN 10 AND 2000", name="ck_inquiries_message_length"
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_inquiries_created_at", "inquiries", ["created_at"], unique=False
    )


def downgrade():
    op.drop_index("ix_inquiries_created_at", table_name="inquiries")
    op.drop_table("inquiries")
    op.drop_index("ix_properties_status_featured_created", table_name="properties")
    op.drop_index("ix_properties_status_price", table_name="properties")
    op.drop_index("ix_properties_status_type", table_name="properties")
    op.drop_index("ix_properties_status_city", table_name="properties")
    op.drop_table("properties")
