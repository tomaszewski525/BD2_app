from datetime import date
from typing import Optional
from pydantic import BaseModel, Field


class DeliveryAcceptResponse(BaseModel):
    message: str = Field(..., description="Confirmation message")
    id_zamowienia_dostaw: int = Field(..., description="ID of the accepted delivery order")
    status: str = Field(..., description="New status of the delivery (e.g., 'przyjęte')")


class DeliveryResponse(BaseModel):
    id: int
    status: str
    data: Optional[str] = Field(None, description="Date of the delivery order")
    wartosc_laczna: float = Field(..., description="Total value of the delivery order")

