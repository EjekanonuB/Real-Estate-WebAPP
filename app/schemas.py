import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class AccountRegistration(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    role: Literal["agent", "realtor", "landlord"]
    company: str | None = Field(default=None, max_length=160)
    phone: str | None = Field(default=None, max_length=40)
    terms_accepted: bool

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value):
        if not value.strip():
            raise ValueError("Name is required")
        return value


class AccountLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: str
    company: str | None
    phone: str | None
    email_verified: bool
    plan_key: str
    subscription_status: str
    listing_limit: int | None
    has_billing_profile: bool
    is_admin: bool = False


class TokenRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)


class EmailRequest(BaseModel):
    email: EmailStr


class PasswordResetComplete(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    password: str = Field(min_length=12, max_length=128)


class BillingPlanRequest(BaseModel):
    plan: Literal["pro", "agency"]


class ListingReportCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reason: Literal[
        "misleading",
        "duplicate",
        "fraudulent",
        "inappropriate",
        "other",
    ]
    details: str = Field(min_length=10, max_length=2000)


class ModerationAction(BaseModel):
    action: Literal["approve", "reject", "suspend"]
    note: str | None = Field(default=None, max_length=2000)


class ReportReview(BaseModel):
    status: Literal["resolved", "dismissed"]


class InquiryCreate(BaseModel):
    property_id: int = Field(gt=0)
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    message: str = Field(min_length=10, max_length=2000)
    consent_to_contact: bool


class PropertyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    city: str
    country: str
    neighborhood: str
    property_type: str
    status: str
    publication_status: str
    price: Decimal
    currency: str
    bedrooms: int
    bathrooms: int
    area_sqm: Decimal
    image_url: str
    description: str
    featured: bool


class ManagedPropertyResponse(PropertyResponse):
    moderation_note: str | None


class PropertyInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=5, max_length=180)
    city: str = Field(min_length=2, max_length=80)
    country: str = Field(min_length=2, max_length=80)
    neighborhood: str = Field(min_length=2, max_length=100)
    property_type: str = Field(min_length=2, max_length=40)
    status: Literal["sale", "rent"]
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="EUR", pattern=r"^[A-Z]{3}$")
    bedrooms: int = Field(ge=0, le=50)
    bathrooms: int = Field(ge=1, le=50)
    area_sqm: Decimal = Field(gt=0, max_digits=8, decimal_places=2)
    image_url: str = Field(pattern=r"^/media/[a-f0-9]{32}\.(jpg|png|webp)$")
    description: str = Field(min_length=20, max_length=10000)
