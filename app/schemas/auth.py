from pydantic import BaseModel, EmailStr, Field


class SignupRequest(BaseModel):
    """Signing up creates a BRAND NEW organization + its first user (owner)."""
    organization_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    organization_slug: str  # which tenant is this user logging into


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str
