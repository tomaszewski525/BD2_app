from datetime import date
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class ParticipantBase(BaseModel):
    imie: str = Field(..., max_length=45, example="Michał")
    nazwisko: str = Field(..., max_length=45, example="Kowalski")
    email: Optional[EmailStr] = Field(None, max_length=150, example="michal@example.com")
    telefon: Optional[str] = Field(None, max_length=20, example="+48123456789")
    data_urodzenia: Optional[date] = Field(None, example="2012-05-15")
    imie_opiekuna: Optional[str] = Field(None, max_length=45, example="Anna")
    nazwisko_opiekuna: Optional[str] = Field(None, max_length=45, example="Kowalska")
    telefon_opiekuna: Optional[str] = Field(None, max_length=20, example="+48987654321")


class ParticipantCreate(ParticipantBase):
    pass


class ParticipantResponse(ParticipantBase):
    id: int

    class Config:
        from_attributes = True


class EnrollmentCreate(BaseModel):
    id_uczestnik: int = Field(..., description="ID uczestnika warsztatów")
    id_grupa_zajeciowa: int = Field(..., description="ID grupy zajęciowej")
    metoda_platnosci: str = Field(..., max_length=45, example="Karta", description="Metoda płatności za zamówienie")


class EnrollmentResponse(BaseModel):
    id: int
    data_zapisu: date
    status: str
    id_grupa_zajeciowa: int
    id_uczestnik: int
    id_zamowienia: int
    imie_uczestnika: str
    nazwisko_uczestnika: str

    class Config:
        from_attributes = True


class EnrollmentStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(aktywny|anulowany|ukończony)$", example="anulowany", description="Nowy status zapisu: aktywny, anulowany, ukończony")


class GroupParticipantInfo(BaseModel):
    id_zapis: int
    id_uczestnik: int
    imie_uczestnika: str
    nazwisko_uczestnika: str
    data_zapisu: date
    status_zapisu: str


class ParticipantHistoryInfo(BaseModel):
    id_zapis: int
    data_zapisu: date
    status_zapisu: str
    id_grupa: int
    nazwa_grupy: str
    id_warsztatu: int
    nazwa_warsztatu: str
