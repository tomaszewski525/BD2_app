from datetime import date
from typing import Optional
from pydantic import BaseModel, Field, EmailStr


class EmployeeBase(BaseModel):
    imie: str = Field(..., max_length=45, example="Andrzej")
    nazwisko: str = Field(..., max_length=45, example="Nowak")
    stanowisko: str = Field(..., max_length=45, example="Sprzedawca")
    data_zatrudnienia: date = Field(..., example="2026-01-15")
    telefon: Optional[str] = Field(None, max_length=20, example="+48555111222")
    email: EmailStr = Field(..., max_length=200, example="a.nowak@artstore.com")
    id_przelozony: Optional[int] = Field(None, description="Self-referential supervisor/manager ID")


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeResponse(EmployeeBase):
    id: int

    class Config:
        from_attributes = True


class InstructorBase(BaseModel):
    imie: str = Field(..., max_length=45, example="Grażyna")
    nazwisko: str = Field(..., max_length=45, example="Wisłocka")
    email: Optional[EmailStr] = Field(None, max_length=150, example="grazyna@paintingclasses.pl")
    telefon: Optional[str] = Field(None, max_length=20, example="+48777888999")
    kwalifikacje: Optional[str] = Field(None, max_length=1000, example="Ukończona ASP, 5 lat doświadczenia w prowadzeniu warsztatów olejnych.")
    id_pracownik: Optional[int] = Field(None, description="Optional employee ID link if instructor is also a regular store worker")


class InstructorCreate(InstructorBase):
    pass


class InstructorUpdate(BaseModel):
    imie: Optional[str] = Field(None, max_length=45)
    nazwisko: Optional[str] = Field(None, max_length=45)
    email: Optional[EmailStr] = Field(None, max_length=150)
    telefon: Optional[str] = Field(None, max_length=20)
    kwalifikacje: Optional[str] = Field(None, max_length=1000)
    id_pracownik: Optional[int] = None


class InstructorResponse(InstructorBase):
    id: int

    class Config:
        from_attributes = True
