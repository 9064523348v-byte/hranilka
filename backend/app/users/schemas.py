from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.users.models import UserRole


class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    username: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserCreateRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8)
    role: UserRole = UserRole.USER


class UserRoleUpdateRequest(BaseModel):
    role: UserRole
