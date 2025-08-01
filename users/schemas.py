# users/schemas.py

from pydantic import BaseModel, EmailStr
from typing import Optional
from enum import Enum

class UserRole(str, Enum):
    ADMIN = "admin"
    EMPLOYEE = "employee"

class UserBase(BaseModel):
    login: str
    name: str
    # New fields
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    department: Optional[str] = None
    

class UserRegister(UserBase):
    password: str
    role: Optional[UserRole] = UserRole.EMPLOYEE

class UserLogin(BaseModel):
    login: str
    password: str

class UserPublic(UserBase):
    id: int
    role: UserRole

    class Config:
        from_attributes = True

class UserUpdate(BaseModel):
    name: Optional[str] = None
    login: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    department: Optional[str] = None

class UserChangePassword(BaseModel):
    current_password: str
    new_password: str
    confirm_new_password: str

    