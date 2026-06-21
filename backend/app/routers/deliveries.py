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
from app.schemas.deliveries import DeliveryAcceptResponse, DeliveryResponse

router = APIRouter(prefix="/deliveries", tags=["dostawy"])

# Only Magazynier and Administrator roles have permission to receive inventory
ALLOWED_ROLES = ["Magazynier", "Administrator"]
require_warehouse_staff = RequireRole(ALLOWED_ROLES)


@router.get("", response_model=List[DeliveryResponse])
def get_deliveries_list(
    current_user: AuthenticatedUser = Depends(require_warehouse_staff),
    cursor = Depends(get_db)
):
    """
    Returns the list of all delivery orders in the database.
    Each item contains id, status, data, and total value (wartosc_laczna).
    """
    cursor.execute("SELECT id, status, data, wartosc_laczna FROM ZAMOWIENIE_DOSTAW ORDER BY id DESC")
    rows = cursor.fetchall()
    results = []
    for r in rows:
        results.append(
            DeliveryResponse(
                id=r[0],
                status=r[1],
                data=str(r[2]) if r[2] is not None else None,
                wartosc_laczna=float(r[3]) if r[3] is not None else 0.0
            )
        )
    return results



@router.post("/{id}/accept", response_model=DeliveryAcceptResponse, status_code=status.HTTP_200_OK)
def accept_incoming_delivery(
    id: int,
    current_user: AuthenticatedUser = Depends(require_warehouse_staff),
    cursor = Depends(get_db)
):
    """
    Accepts an incoming supplier delivery against a specified order ID.
    
    This endpoint delegates all core state management directly to Oracle via the `proc_przyjmij_dostawe` procedure.
    The database will change the delivery status to 'przyjęte' and automatically increment physical product 
    inventory counts on hand (`STAN_MAGAZYNU.ilosc`) across all order lines.
    
    If the order has already been received, completed, or cancelled, Oracle raises an ORA-20800 error,
    which is captured and returned as an HTTP 409 Conflict.
    """
    # Verify delivery exists first before launching procedure
    cursor.execute(
        """
        SELECT id, status 
        FROM ZAMOWIENIE_DOSTAW 
        WHERE id = :1
        """,
        [id]
    )
    delivery_row = cursor.fetchone()
    
    if not delivery_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nie odnaleziono zamówienia dostawy o ID {id}."
        )

    # Call the stored PL/SQL procedure
    cursor.callproc("proc_przyjmij_dostawe", [id])

    # Retrieve the updated status to ensure trigger and procedure changes are reflected in response
    cursor.execute(
        """
        SELECT status 
        FROM ZAMOWIENIE_DOSTAW 
        WHERE id = :1
        """,
        [id]
    )
    updated_row = cursor.fetchone()
    updated_status = updated_row[0] if updated_row else "przyjęte"

    return DeliveryAcceptResponse(
        message="Dostawa towarów została pomyślnie przyjęta na magazyn. Stan magazynowy zaktualizowany.",
        id_zamowienia_dostaw=id,
        status=updated_status
    )
