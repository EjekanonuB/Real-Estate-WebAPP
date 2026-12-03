"""Add billing, account verification, recovery and listing moderation.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "accounts",
        sa.Column(
            "email_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "accounts",
        sa.Column(
            "plan_key",
            sa.String(length=20),
            server_default="free",
            nullable=False,
        ),
    )
    op.add_column(
        "accounts",
        sa.Column(
            "session_version", sa.Integer(), server_default="0", nullable=False
        ),
    )
    op.add_column(
        "accounts",
        sa.Column(
            "subscription_status",
            sa.String(length=30),
            server_default="inactive",
            nullable=False,
        ),
    )
    op.add_column("accounts", sa.Column("stripe_customer_id", sa.String(length=120)))
    op.add_column(
        "accounts", sa.Column("stripe_subscription_id", sa.String(length=120))
    )
    op.create_index(
        "ix_accounts_stripe_customer_id",
        "accounts",
        ["stripe_customer_id"],
        unique=True,
    )
    op.create_index(
        "ix_accounts_stripe_subscription_id",
        "accounts",
        ["stripe_subscription_id"],
        unique=True,
    )

    with op.batch_alter_table("properties") as batch_op:
        batch_op.drop_constraint("ck_properties_publication_status", type_="check")
        batch_op.create_check_constraint(
            "ck_properties_publication_status",
            "publication_status IN ('draft', 'pending_review', 'published', "
            "'rejected', 'archived', 'suspended')",
        )
        batch_op.add_column(sa.Column("moderation_note", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("reviewed_by", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_properties_reviewed_by_accounts",
            "accounts",
            ["reviewed_by"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "account_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=20), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "purpose IN ('verify_email', 'reset_password')",
            name="ck_account_tokens_purpose",
        ),
        sa.ForeignKeyConstraint(
            ["account_id"], ["accounts.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(
        "ix_account_tokens_account_purpose",
        "account_tokens",
        ["account_id", "purpose"],
    )
    op.create_index("ix_account_tokens_expires_at", "account_tokens", ["expires_at"])

    op.create_table(
        "listing_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("property_id", sa.Integer(), nullable=False),
        sa.Column("reporter_id", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="open", nullable=False
        ),
        sa.Column("reviewer_id", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('open', 'resolved', 'dismissed')",
            name="ck_listing_reports_status",
        ),
        sa.ForeignKeyConstraint(
            ["property_id"], ["properties.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["reporter_id"], ["accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_id"], ["accounts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "property_id", "reporter_id", name="uq_listing_reports_property_reporter"
        ),
    )
    op.create_index(
        "ix_listing_reports_status_created",
        "listing_reports",
        ["status", "created_at"],
    )

    op.create_table(
        "billing_webhook_events",
        sa.Column("event_id", sa.String(length=120), nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("event_id"),
    )


def downgrade():
    op.drop_table("billing_webhook_events")
    op.drop_index("ix_listing_reports_status_created", table_name="listing_reports")
    op.drop_table("listing_reports")
    op.drop_index("ix_account_tokens_expires_at", table_name="account_tokens")
    op.drop_index("ix_account_tokens_account_purpose", table_name="account_tokens")
    op.drop_table("account_tokens")
    with op.batch_alter_table("properties") as batch_op:
        batch_op.drop_constraint(
            "fk_properties_reviewed_by_accounts", type_="foreignkey"
        )
        batch_op.drop_column("reviewed_by")
        batch_op.drop_column("reviewed_at")
        batch_op.drop_column("moderation_note")
        batch_op.drop_constraint(
            "ck_properties_publication_status", type_="check"
        )
        batch_op.create_check_constraint(
            "ck_properties_publication_status",
            "publication_status IN ('draft', 'published', 'archived')",
        )
    op.drop_index("ix_accounts_stripe_subscription_id", table_name="accounts")
    op.drop_index("ix_accounts_stripe_customer_id", table_name="accounts")
    op.drop_column("accounts", "stripe_subscription_id")
    op.drop_column("accounts", "stripe_customer_id")
    op.drop_column("accounts", "subscription_status")
    op.drop_column("accounts", "session_version")
    op.drop_column("accounts", "plan_key")
    op.drop_column("accounts", "email_verified")
