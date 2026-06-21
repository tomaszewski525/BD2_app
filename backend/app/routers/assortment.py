from typing import List
from fastapi import APIRouter, Depends, HTTPException, status

try:
    import oracledb
except ImportError:
    class _OracleFallback:
        NUMBER = object
        DatabaseError = Exception

    oracledb = _OracleFallback()

from app.auth import AuthenticatedUser, RequireRole
from app.database.connection import get_db
from app.schemas.assortment import (
    CategoryCreate,
    CategoryResponse,
    ProductCreate,
    ProductResponse,
    ProductPriceUpdate,
)

router = APIRouter(prefix="/assortment", tags=["asortyment"])

# Access authorization configuration matching section 4.5 & prompt requirements
# Asortyment: Sprzedawca (O), Magazynier (O), Koordynator (O), Administrator (P)
WRITE_ROLES = ["Administrator"]
READ_ROLES = ["Sprzedawca", "Magazynier", "Koordynator warsztatów", "Administrator"]

require_write_access = RequireRole(WRITE_ROLES)
require_read_access = RequireRole(READ_ROLES)


# --- 1. KATEGORIE SŁOWNIKOWE ---

@router.get("/categories", response_model=List[CategoryResponse])
def get_categories(
    current_user: AuthenticatedUser = Depends(require_read_access),
    cursor = Depends(get_db)
):
    """
    Lists the product categories dictionary tree.
    """
    cursor.execute(
        """
        SELECT id, nazwa, opis, id_kategoria_nadrz
        FROM KATEGORIA
        ORDER BY id_kategoria_nadrz NULLS FIRST, nazwa
        """
    )
    rows = cursor.fetchall()
    
    categories = []
    for r in rows:
        categories.append(
            CategoryResponse(
                id=r[0],
                nazwa=r[1],
                opis=r[2],
                id_kategoria_nadrz=r[3]
            )
        )
    return categories


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    category: CategoryCreate,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Spawns a new category branch in the catalog tree.
    """
    new_id_var = cursor.var(oracledb.NUMBER)
    cursor.execute(
        """
        INSERT INTO KATEGORIA (nazwa, opis, id_kategoria_nadrz)
        VALUES (:1, :2, :3)
        RETURNING id INTO :4
        """,
        [
            category.nazwa,
            category.opis,
            category.id_kategoria_nadrz,
            new_id_var
        ]
    )
    new_id = int(new_id_var.getvalue()[0])
    return {**category.dict(), "id": new_id}


# --- 2. KATALOG PRODUKTÓW ---

@router.get("/products", response_model=List[ProductResponse])
def get_products(
    current_user: AuthenticatedUser = Depends(require_read_access),
    cursor = Depends(get_db)
):
    """
    Lists active products or workshop services catalog elements.
    """
    cursor.execute(
        """
        SELECT id, nazwa, kod_sku, cena_sprzedazy, cena_zakupu, jednostka_miary, typ, opis, id_kategoria, id_dostawca
        FROM PRODUKT
        ORDER BY nazwa
        """
    )
    rows = cursor.fetchall()
    
    products = []
    for r in rows:
        products.append(
            ProductResponse(
                id=r[0],
                nazwa=r[1],
                kod_sku=r[2],
                cena_sprzedazy=r[3],
                cena_zakupu=r[4],
                jednostka_miary=r[5],
                typ=r[6],
                opis=r[7],
                id_kategoria=r[8],
                id_dostawca=r[9]
            )
        )
    return products


@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    product: ProductCreate,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Adds a new item or service listing into active product catalog indexes.
    """
    new_id_var = cursor.var(oracledb.NUMBER)
    cursor.execute(
        """
        INSERT INTO PRODUKT (nazwa, kod_sku, cena_sprzedazy, cena_zakupu, jednostka_miary, typ, opis, id_kategoria, id_dostawca)
        VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9)
        RETURNING id INTO :10
        """,
        [
            product.nazwa,
            product.kod_sku,
            float(product.cena_sprzedazy),
            float(product.cena_zakupu) if product.cena_zakupu is not None else None,
            product.jednostka_miary,
            product.typ,
            product.opis,
            product.id_kategoria,
            product.id_dostawca,
            new_id_var
        ]
    )
    new_id = int(new_id_var.getvalue()[0])
    return {**product.dict(), "id": new_id}


@router.put("/products/{id}/price", response_model=ProductResponse)
def update_product_price(
    id: int,
    payload: ProductPriceUpdate,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Updates the sale price of a product catalog item.
    """
    cursor.execute(
        "UPDATE PRODUKT SET cena_sprzedazy = :1 WHERE id = :2",
        [float(payload.cena_sprzedazy), id]
    )
    # Fetch back updated product
    cursor.execute(
        "SELECT id, nazwa, kod_sku, cena_sprzedazy, cena_zakupu, jednostka_miary, typ, opis, id_kategoria, id_dostawca FROM PRODUKT WHERE id = :1",
        [id]
    )
    r = cursor.fetchone()
    if not r:
        raise HTTPException(status_code=404, detail="Product not found")
    return ProductResponse(
        id=r[0],
        nazwa=r[1],
        kod_sku=r[2],
        cena_sprzedazy=r[3],
        cena_zakupu=r[4],
        jednostka_miary=r[5],
        typ=r[6],
        opis=r[7],
        id_kategoria=r[8],
        id_dostawca=r[9]
    )
