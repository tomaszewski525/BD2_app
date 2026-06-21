from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None
    role: Optional[str] = None


class UserLogin(BaseModel):
    username: str = Field(..., example="pracownik1")
    password: str = Field(..., example="haslo123")


class UserResponse(BaseModel):
    id: int
    username: str
    imie: str
    nazwisko: str
    stanowisko: str
    role: str
