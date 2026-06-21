from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, condecimal


class WarehouseStateResponse(BaseModel):
    id: int
    id_produkt: int
    nazwa_produktu: str
    kod_sku: Optional[str] = None
    ilosc: float = Field(..., description="Physical on hand quantity in stock")
    ilosc_rezerw: float = Field(..., description="Blocked quantity reserved for active workshops")
    min_ilosc: Optional[float] = None
    max_ilosc: Optional[float] = None
    dostepna_ilosc: float = Field(..., description="Available stock available for raw immediate sale: calculated dynamically using fn_dostepna_ilosc")
    data_aktualizacji: datetime

    class Config:
        from_attributes = True


class StockCorrectionRequest(BaseModel):
    id_produkt: int = Field(..., description="Target product ID to adjust")
    ilosc_nowa: condecimal(ge=0, max_digits=10, decimal_places=2) = Field(..., description="New precise absolute physical stock qty on hand")
    min_ilosc: Optional[condecimal(ge=0, max_digits=10, decimal_places=2)] = None
    max_ilosc: Optional[condecimal(ge=0, max_digits=10, decimal_places=2)] = None
