from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, condecimal, conint


class SalesOrderItem(BaseModel):
    id_produkt: int = Field(..., description="ID of the purchased product")
    ilosc: conint(gt=0) = Field(..., description="Quantity of the purchased product (must be greater than 0)")
    cena_jedn: condecimal(gt=0, max_digits=10, decimal_places=2) = Field(..., description="Unit price at the time of purchase")
    rabat: condecimal(ge=0, le=100, max_digits=5, decimal_places=2) = Field(0.0, description="Optional discount percent (0.0 to 100.0)")


class SalesOrderCreate(BaseModel):
    id_klient: Optional[int] = Field(None, description="Optional ID of the client (required for store purchases by trg_ZAMOWIENIE_klient trigger)")
    metoda_platnosci: str = Field(..., max_length=45, example="Karta", description="Payment method: Karta, Gotówka, Przelew")
    pozycje: List[SalesOrderItem] = Field(..., min_items=1, description="List of items in the sales order")


class SalesOrderResponseItem(BaseModel):
    id: int
    id_produkt: int
    nazwa_produktu: Optional[str] = None
    ilosc: int
    cena_jedn: float
    rabat: float
    wartosc_pozycji: float


class SalesOrderResponse(BaseModel):
    id_zamowienia: int
    data: datetime
    status: str
    typ: str
    metoda_platnosci: Optional[str] = None
    kwota_laczna: float
    id_klient: Optional[int] = None
    id_pracownik: int
    pozycje: List[SalesOrderResponseItem] = []

    class Config:
        from_attributes = True
