from typing import Optional
from pydantic import BaseModel, Field, condecimal


class CategoryBase(BaseModel):
    nazwa: str = Field(..., max_length=100, example="Pędzle")
    opis: Optional[str] = Field(None, max_length=1000, example="Pędzle płaskie, okrągłe itp.")
    id_kategoria_nadrz: Optional[int] = Field(None, description="Self-referential parent category ID")


class CategoryCreate(CategoryBase):
    pass


class CategoryResponse(CategoryBase):
    id: int

    class Config:
        from_attributes = True


class ProductBase(BaseModel):
    nazwa: str = Field(..., max_length=100, example="Farba Olejna Karmin")
    kod_sku: Optional[str] = Field(None, max_length=20, example="FO-KARMIN-50")
    cena_sprzedazy: condecimal(gt=0, max_digits=10, decimal_places=2) = Field(..., description="Retail sale price")
    cena_zakupu: Optional[condecimal(ge=0, max_digits=10, decimal_places=2)] = Field(None, description="Supplier buy price")
    jednostka_miary: str = Field(..., max_length=45, example="Sztuka", description="e.g. Sztuka, Zestaw, Opakowanie")
    typ: str = Field(..., max_length=45, example="towar", description="Either 'towar' (physical item) or 'usługa' (workshop class)")
    opis: Optional[str] = Field(None, max_length=1000, example="Tubka 50ml farby olejnej.")
    id_kategoria: int = Field(..., description="Product Category ID link")
    id_dostawca: Optional[int] = Field(None, description="Optional main Vendor Supplier ID link")


class ProductCreate(ProductBase):
    pass


class ProductResponse(ProductBase):
    id: int

    class Config:
        from_attributes = True


class ProductPriceUpdate(BaseModel):
    cena_sprzedazy: float = Field(..., gt=0, description="New sale price of the product")
