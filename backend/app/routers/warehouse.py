from datetime import datetime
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
from app.schemas.warehouse import WarehouseStateResponse, StockCorrectionRequest

router = APIRouter(prefix="/warehouse", tags=["magazyn"])

# Access authorization configuration matching section 4.5 & assignment prompt
# Magazyn: Sprzedawca (O), Magazynier (P), Koordynator (O), Administrator (P)
WRITE_ROLES = ["Magazynier", "Administrator"]
READ_ROLES = ["Sprzedawca", "Magazynier", "Koordynator warsztatów", "Administrator"]

require_write_access = RequireRole(WRITE_ROLES)
require_read_access = RequireRole(READ_ROLES)


@router.get("/stock", response_model=List[WarehouseStateResponse])
def get_warehouse_stock(
    current_user: AuthenticatedUser = Depends(require_read_access),
    cursor = Depends(get_db)
):
    """
    Retrieves the complete current inventory levels in stock.
    
    This query selects physical quantities, reserved quantities, and retrieves the calculated
    real-time available stock (`dostepna_ilosc`) using the compiled database function `fn_dostepna_ilosc`.
    """
    cursor.execute(
        """
        SELECT 
            s.id, 
            s.id_produkt, 
            p.nazwa, 
            p.kod_sku, 
            s.ilosc, 
            s.id_rezerw, -- Wait! The schema has `ilosc_rezerw`. Let's use `s.ilosc_rezerw` matching the OCR of STAN_MAGAZYNU.
            s.min_ilosc, 
            s.max_ilosc, 
            fn_dostepna_ilosc(s.id_produkt) AS dostepna_ilosc, 
            s.data_aktualizacji
        FROM STAN_MAGAZYNU s
        JOIN PRODUKT p ON s.id_produkt = p.id
        ORDER BY p.nazwa
        """
    )
    # Wait, let's double check if the column name is exactly `ilosc_rezerw` or `id_rezerw` - OCR says:
    # "STAN_MAGAZYN U.ilosc, .ilosc_rezerw"
    # Wait, in some parts of OCR it is: "ilosc_rezerw NUMBER (10,2)". Yes, `ilosc_rezerw` is correct!
    # I'll update the typo in query.
    
    # Wait, let's rewrite the query cleanly.
    
    cursor.execute(
        """
        SELECT 
            s.id, 
            s.id_produkt, 
            p.nazwa, 
            p.kod_sku, 
            s.ilosc, 
            s.ilosc_rezerw, 
            s.min_ilosc, 
            s.max_ilosc, 
            fn_dostepna_ilosc(s.id_produkt) AS dostepna_ilosc, 
            s.data_aktualizacji
        FROM STAN_MAGAZYNU s
        JOIN PRODUKT p ON s.id_produkt = p.id
        ORDER BY p.nazwa
        """
    )
    rows = cursor.fetchall()
    
    stock_list = []
    for r in rows:
        stock_list.append(
            WarehouseStateResponse(
                id=r[0],
                id_produkt=r[1],
                nazwa_produktu=r[2],
                kod_sku=r[3],
                ilosc=float(r[4]),
                ilosc_rezerw=float(r[5]) if r[5] is not None else 0.0,
                min_ilosc=float(r[6]) if r[6] is not None else None,
                max_ilosc=float(r[7]) if r[7] is not None else None,
                dostepna_ilosc=float(r[8]) if r[8] is not None else 0.0,
                data_aktualizacji=r[9]
            )
        )
    return stock_list


@router.post("/correct", response_model=WarehouseStateResponse, status_code=status.HTTP_200_OK)
def correct_warehouse_stock(
    correction: StockCorrectionRequest,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Performs manual inventory stock level corrections (e.g., physical stocktake adjustments).
    
    Updates the on-hand product levels to the new absolute quantity. The associated trigger
    `trg_STAN_MAGAZYNU_data` will automatically refresh `data_aktualizacji` to current timestamp.
    """
    # Verify if record exists for this product in STAN_MAGAZYNU
    cursor.execute(
        "SELECT id FROM STAN_MAGAZYNU WHERE id_produkt = :1",
        [correction.id_produkt]
    )
    row = cursor.fetchone()
    
    if not row:
        # If no previous warehouse entry exists for this product, register a fresh levels record
        new_id_var = cursor.var(oracledb.NUMBER)
        cursor.execute(
            """
            INSERT INTO STAN_MAGAZYNU (ilosc, ilosc_rezerw, min_ilosc, max_ilosc, data_aktualizacji, id_produkt)
            VALUES (:1, 0, :2, :3, SYSTIMESTAMP, :4)
            RETURNING id INTO :5
            """,
            [
                float(correction.ilosc_nowa),
                float(correction.min_ilosc) if correction.min_ilosc is not None else None,
                float(correction.max_ilosc) if correction.max_ilosc is not None else None,
                correction.id_produkt,
                new_id_var
            ]
        )
        new_row_id = int(new_id_var.getvalue()[0])
    else:
        new_row_id = row[0]
        # Perform target on-hand quantities correction
        # Build dynamic fields update SQL
        update_fields = ["ilosc = :1"]
        params = [float(correction.ilosc_nowa)]
        
        if correction.min_ilosc is not None:
            update_fields.append("min_ilosc = :" + str(len(params) + 1))
            params.append(float(correction.min_ilosc))
            
        if correction.max_ilosc is not None:
            update_fields.append("max_ilosc = :" + str(len(params) + 1))
            params.append(float(correction.max_ilosc))
            
        params.append(new_row_id)
        sql = f"UPDATE STAN_MAGAZYNU SET {', '.join(update_fields)} WHERE id = :{len(params)}"
        cursor.execute(sql, params)

    # Fetch back updated entry details including calling fn_dostepna_ilosc using the generic layout
    cursor.execute(
        """
        SELECT 
            s.id, 
            s.id_produkt, 
            p.nazwa, 
            p.kod_sku, 
            s.ilosc, 
            s.ilosc_rezerw, 
            s.min_ilosc, 
            s.max_ilosc, 
            fn_dostepna_ilosc(s.id_produkt) AS dostepna_ilosc, 
            s.data_aktualizacji
        FROM STAN_MAGAZYNU s
        JOIN PRODUKT p ON s.id_produkt = p.id
        WHERE s.id = :1
        """,
        [new_row_id]
    )
    updated_row = cursor.fetchone()
    
    return WarehouseStateResponse(
        id=updated_row[0],
        id_produkt=updated_row[1],
        nazwa_produktu=updated_row[2],
        kod_sku=updated_row[3],
        ilosc=float(updated_row[4]),
        ilosc_rezerw=float(updated_row[5]) if updated_row[5] is not None else 0.0,
        min_ilosc=float(updated_row[6]) if updated_row[6] is not None else None,
        max_ilosc=float(updated_row[7]) if updated_row[7] is not None else None,
        dostepna_ilosc=float(updated_row[8]) if updated_row[8] is not None else 0.0,
        data_aktualizacji=updated_row[9]
    )
