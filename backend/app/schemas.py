from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    role: Literal["super_admin", "admin", "operator", "support", "client"]
    is_active: bool


class LoginResponse(BaseModel):
    user: UserResponse
