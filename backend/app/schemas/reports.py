from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# --- SALES SCHEMAS ---

class SalesPeriodReportRow(BaseModel):
    typ_zamowienia: str = Field(..., description="Typ zamówienia (sklepowe / warsztatowe)")
    metoda_platnosci: Optional[str] = Field(None, description="Metoda płatności")
    status: str = Field(..., description="Status realizacyjny")
    liczba_zamowien: int = Field(..., description="Łączna ilość transakcji")
    suma_kwot: float = Field(..., description="Sumaryczna wartość")
    srednia_wartosc: float = Field(..., description="Średnia wartość zamówienia")


# --- WAREHOUSE SCHEMAS ---

class WarehouseStateReportRow(BaseModel):
    id_produkt: int
    nazwa_produktu: str
    kod_sku: Optional[str] = None
    ilosc_dostepna: float = Field(..., description="Bieżący stan wolny")
    ilosc_zarezerwowana: float = Field(..., description="Ilość zablokowana na warsztaty")
    min_ilosc: Optional[float] = None
    max_ilosc: Optional[float] = None
    wartosc_zakupu: float = Field(..., description="Wycena zapasów w cenach zakupu")


# --- WORKSHOP SCHEMAS ---

class WorkshopOccupancyReportRow(BaseModel):
    id_grupy: int
    nazwa_grupy: str
    id_warsztatu: int
    nazwa_warsztatu: str
    max_uczestnikow: int = Field(..., description="Limit miejsc z definicji warsztatu")
    liczba_zapisanych: int = Field(..., description="Utrwalona liczba aktywnych zapisów")
    procent_oblozenia: float = Field(..., description="Procentowe obłożenie grupy")


# --- MANAGEMENT SCHEMAS ---

class FinancialSummaryReportRow(BaseModel):
    kategoria: str = Field(..., description="Kategoria przepływu (Przychody ze sprzedaży, Przychody z warsztatów, Koszty zakupów)")
    suma: float = Field(..., description="Suma operacji finansowych w wybranym przedziale")
