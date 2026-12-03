"""Add realtor accounts and owned/published property listings.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("company", sa.String(length=160), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('agent', 'realtor', 'landlord')", name="ck_accounts_role"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_accounts_email"),
    )
    with op.batch_alter_table("properties") as batch_op:
        batch_op.add_column(sa.Column("owner_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "publication_status",
                sa.String(length=20),
                server_default="published",
                nullable=False,
            )
        )
        batch_op.create_foreign_key(
            "fk_properties_owner_id_accounts",
            "accounts",
            ["owner_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_check_constraint(
            "ck_properties_status", "status IN ('sale', 'rent')"
        )
        batch_op.create_check_constraint(
            "ck_properties_publication_status",
            "publication_status IN ('draft', 'published', 'archived')",
        )
        batch_op.create_index("ix_properties_owner", ["owner_id"])
        batch_op.create_index("ix_properties_publication_status", ["publication_status"])
    op.create_index(
        "ix_properties_status_city",
        "properties",
        ["status", sa.text("lower(city)")],
    )
    op.create_index(
        "ix_properties_status_type",
        "properties",
        ["status", sa.text("lower(property_type)")],
    )


def downgrade():
    with op.batch_alter_table("properties") as batch_op:
        batch_op.drop_index("ix_properties_publication_status")
        batch_op.drop_index("ix_properties_owner")
        batch_op.drop_constraint("ck_properties_publication_status", type_="check")
        batch_op.drop_constraint("ck_properties_status", type_="check")
        batch_op.drop_constraint(
            "fk_properties_owner_id_accounts", type_="foreignkey"
        )
        batch_op.drop_column("publication_status")
        batch_op.drop_column("owner_id")
    op.drop_table("accounts")
