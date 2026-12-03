from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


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
    price: Decimal
    currency: str
    bedrooms: int
    bathrooms: int
    area_sqm: Decimal
    image_url: str
    description: str
    featured: bool


class InquiryCreate(BaseModel):
    property_id: int = Field(gt=0)
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    message: str = Field(min_length=10, max_length=2000)
    consent_to_contact: bool
