from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field, condecimal, conint


class WorkshopBase(BaseModel):
    nazwa: str = Field(..., max_length=100, example="Malarstwo Akwarelowe dla Początkujących")
    opis: Optional[str] = Field(None, max_length=1000, example="Nauka podstawowych technik malowania akwarelami.")
    poziom_trudnosci: Optional[str] = Field("Początkujący", max_length=45, example="Początkujący")
    czas_trwania_min: Optional[int] = Field(120, description="Duration of a single class block in minutes")
    max_uczestnikow: int = Field(..., description="Maximum physical seats available")
    cena_uczestnika: condecimal(gt=0, max_digits=10, decimal_places=2) = Field(..., description="Cost per participant")


class WorkshopCreate(WorkshopBase):
    pass


class WorkshopResponse(WorkshopBase):
    id: int

    class Config:
        from_attributes = True


class WorkshopCycleBase(BaseModel):
    czestotliwosc: str = Field(..., max_length=45, example="Co tydzień")
    data_rozpoczecia: date = Field(..., example="2026-09-01")
    data_zakonczenia: Optional[date] = Field(None, example="2026-12-01")
    dzien_tygodnia: Optional[str] = Field(None, max_length=45, example="Wtorek")
    id_warsztat: int = Field(..., description="Associated Workshop definition ID")


class WorkshopCycleCreate(WorkshopCycleBase):
    pass


class WorkshopCycleResponse(WorkshopCycleBase):
    id: int

    class Config:
        from_attributes = True


class WorkshopEditionBase(BaseModel):
    numer_zajec: int = Field(..., description="The sequence index of the workshop meeting")
    status: str = Field("zaplanowana", max_length=45, example="zaplanowana")
    id_cykl_warsztatow: int = Field(..., description="Associated Workshop cycle ID")


class WorkshopEditionCreate(WorkshopEditionBase):
    pass


class WorkshopEditionResponse(WorkshopEditionBase):
    id: int
    id_warsztat: int = Field(..., description="Redundant parent Workshop definition ID updated automatically by trg_EDYCJA_WARSZTATU_warsztat trigger")

    class Config:
        from_attributes = True


class WorkshopGroupBase(BaseModel):
    nazwa: str = Field(..., max_length=100, example="Grupa Poranna A")
    id_cykl_warsztatow: int = Field(..., description="Associated Workshop cycle ID")
    id_opiekun: int = Field(..., description="Instructor/Caregiver ID assigned to this group")


class WorkshopGroupCreate(WorkshopGroupBase):
    pass


class WorkshopGroupResponse(WorkshopGroupBase):
    id: int
    liczba_zapisanych: int = Field(0, description="Aggregated count maintained in real-time by trigger trg_ZAPIS_NA_GRUPE_licznik")

    class Config:
        from_attributes = True
