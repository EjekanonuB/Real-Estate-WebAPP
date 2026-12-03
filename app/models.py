from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index
from sqlalchemy import Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import relationship

from app.database import Base


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(
            "role IN ('agent', 'realtor', 'landlord')", name="ck_accounts_role"
        ),
        UniqueConstraint("email", name="uq_accounts_email"),
    )

    id = Column(Integer, primary_key=True)
    email = Column(String(254), nullable=False)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False)
    company = Column(String(160), nullable=True)
    phone = Column(String(40), nullable=True)
    terms_accepted_at = Column(DateTime(timezone=True), nullable=False)
    email_verified = Column(Boolean, nullable=False, default=False, server_default="false")
    session_version = Column(Integer, nullable=False, default=0, server_default="0")
    plan_key = Column(String(20), nullable=False, default="free", server_default="free")
    subscription_status = Column(
        String(30), nullable=False, default="inactive", server_default="inactive"
    )
    stripe_customer_id = Column(String(120), nullable=True, unique=True)
    stripe_subscription_id = Column(String(120), nullable=True, unique=True)
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    properties = relationship(
        "Property", back_populates="owner", foreign_keys="Property.owner_id"
    )
    email_tokens = relationship(
        "AccountToken", back_populates="account", cascade="all, delete-orphan"
    )


class Property(Base):
    __tablename__ = "properties"
    __table_args__ = (
        CheckConstraint("price > 0", name="ck_properties_price_positive"),
        CheckConstraint("bedrooms >= 0", name="ck_properties_bedrooms_nonnegative"),
        CheckConstraint("area_sqm > 0", name="ck_properties_area_positive"),
        CheckConstraint("status IN ('sale', 'rent')", name="ck_properties_status"),
        CheckConstraint(
            "publication_status IN ('draft', 'pending_review', 'published', "
            "'rejected', 'archived', 'suspended')",
            name="ck_properties_publication_status",
        ),
        Index("ix_properties_status_price", "status", "price"),
        Index("ix_properties_owner", "owner_id"),
        Index("ix_properties_publication_status", "publication_status"),
    )

    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True)
    slug = Column(String(120), unique=True, nullable=False)
    title = Column(String(180), nullable=False)
    city = Column(String(80), nullable=False)
    country = Column(String(80), nullable=False)
    neighborhood = Column(String(100), nullable=False)
    property_type = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default="sale")
    publication_status = Column(
        String(20), nullable=False, default="published", server_default="published"
    )
    price = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="NGN")
    bedrooms = Column(Integer, nullable=False, default=0)
    bathrooms = Column(Integer, nullable=False, default=1)
    area_sqm = Column(Numeric(8, 2), nullable=False)
    image_url = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    featured = Column(Boolean, nullable=False, default=False)
    moderation_note = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_by = Column(Integer, ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    owner = relationship(
        "Account", back_populates="properties", foreign_keys=[owner_id]
    )
    inquiries = relationship("Inquiry", back_populates="property")
    reports = relationship("ListingReport", back_populates="property")


class AccountToken(Base):
    __tablename__ = "account_tokens"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('verify_email', 'reset_password')",
            name="ck_account_tokens_purpose",
        ),
        Index("ix_account_tokens_account_purpose", "account_id", "purpose"),
        Index("ix_account_tokens_expires_at", "expires_at"),
    )

    id = Column(Integer, primary_key=True)
    account_id = Column(
        Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False
    )
    token_hash = Column(String(64), nullable=False, unique=True)
    purpose = Column(String(20), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    account = relationship("Account", back_populates="email_tokens")


class ListingReport(Base):
    __tablename__ = "listing_reports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'resolved', 'dismissed')",
            name="ck_listing_reports_status",
        ),
        UniqueConstraint(
            "property_id", "reporter_id", name="uq_listing_reports_property_reporter"
        ),
        Index("ix_listing_reports_status_created", "status", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    property_id = Column(
        Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False
    )
    reporter_id = Column(
        Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False
    )
    reason = Column(String(40), nullable=False)
    details = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="open", server_default="open")
    reviewer_id = Column(Integer, ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    property = relationship("Property", back_populates="reports")
    reporter = relationship("Account", foreign_keys=[reporter_id])
    reviewer = relationship("Account", foreign_keys=[reviewer_id])


class BillingWebhookEvent(Base):
    __tablename__ = "billing_webhook_events"

    event_id = Column(String(120), primary_key=True)
    event_type = Column(String(120), nullable=False)
    processed_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


Index("ix_properties_status_city", Property.status, func.lower(Property.city))
Index("ix_properties_status_type", Property.status, func.lower(Property.property_type))
Index(
    "ix_properties_status_featured_created",
    Property.status,
    Property.featured.desc(),
    Property.created_at.desc(),
)


class Inquiry(Base):
    __tablename__ = "inquiries"
    __table_args__ = (
        CheckConstraint("length(full_name) BETWEEN 2 AND 120", name="ck_inquiries_name_length"),
        CheckConstraint("length(message) BETWEEN 10 AND 2000", name="ck_inquiries_message_length"),
        Index("ix_inquiries_created_at", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    property_id = Column(
        Integer, ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False
    )
    full_name = Column(String(120), nullable=False)
    email = Column(String(254), nullable=False)
    message = Column(Text, nullable=False)
    consent_to_contact = Column(Boolean, nullable=False)
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    property = relationship("Property", back_populates="inquiries")
