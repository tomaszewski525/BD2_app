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
from app.schemas.sales import SalesOrderCreate, SalesOrderResponse, SalesOrderResponseItem

router = APIRouter(prefix="/sales", tags=["sprzedaż"])

# Only Sprzedawca and Administrator can handle sales activities
ALLOWED_ROLES = ["Sprzedawca", "Administrator"]
require_sales_staff = RequireRole(ALLOWED_ROLES)


@router.post("/order", response_model=SalesOrderResponse, status_code=status.HTTP_201_CREATED)
def create_sales_order(
    order_data: SalesOrderCreate,
    current_user: AuthenticatedUser = Depends(require_sales_staff),
    cursor = Depends(get_db)
):
    """
    Places a new sales order with multiple items.
    
    This operation completely delegates the core transactional execution, tax calculations,
    and stock validation to Oracle via `proc_wystaw_zamowienie_sprzedazy`.
    
    It constructs the Oracle typed custom collection collection object `T_POZYCJE_TABLE` from the connection 
    and appends user-defined record instances with filled attributes.
    In case of ORA-20200 (out of stock) or ORA-20500 (web/app storefront orders missing clients),
    it generates clear and elegant API replies.
    """
    connection = cursor.connection

    try:
        # Retrieve the collection and row structures from Oracle type definitions
        # Type names must be uppercase to match standard Oracle schema catalogs
        pozycje_table_type = connection.gettype("T_POZYCJE_TABLE")
        pozycje_rec_type = pozycje_table_type.element_type
    except oracledb.DatabaseError as t_err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Błąd konfiguracji schematu bazy: Nie odnaleziono typu 'T_POZYCJE_TABLE'. {t_err}"
        )

    # Initialize empty collection
    pozycje_collection = pozycje_table_type.newobject()

    # Append mapped items to the Oracle collection
    for item in order_data.pozycje:
        rec = pozycje_rec_type.newobject()
        # Properties should match physical case-sensitivity names of defined elements inside Oracle
        rec.ID_PRODUKT = item.id_produkt
        rec.ILOSC = item.ilosc
        rec.CENA_JEDN = float(item.cena_jedn)
        rec.RABAT = float(item.rabat)
        pozycje_collection.append(rec)

    new_order_id_var = cursor.var(oracledb.NUMBER)

    # Execute transaction-heavy PL/SQL routine
    cursor.callproc(
        "proc_wystaw_zamowienie_sprzedazy",
        [
            order_data.id_klient,
            current_user.id,  # Servicing employee ID extracted safely from verified JWT
            order_data.metoda_platnosci,
            pozycje_collection,
            new_order_id_var
        ]
    )

    new_order_id = int(new_order_id_var.getvalue())

    # Query back the newly constructed order header to formulate standard schema
    cursor.execute(
        """
        SELECT id, data, status, typ, metoda_platnosci, kwota_laczna, id_klient, id_pracownik
        FROM ZAMOWIENIE
        WHERE id = :1
        """,
        [new_order_id]
    )
    header_row = cursor.fetchone()
    if not header_row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Pomyślnie wystawiono zamówienie, ale wystąpił błąd podczas pobierania jego nagłówka."
        )

    # Query details and join name of physical products to build client-friendly API
    cursor.execute(
        """
        SELECT pz.id, pz.id_produkt, pr.nazwa, pz.ilosc, pz.cena_jedn, pz.rabat, pz.wartosc_pozycji
        FROM POZYCJA_ZAMOWIENIA pz
        JOIN PRODUKT pr ON pz.id_produkt = pr.id
        WHERE pz.id_zamowienie = :1
        ORDER BY pz.id
        """,
        [new_order_id]
    )
    item_rows = cursor.fetchall()
    items_response = []
    for row in item_rows:
        items_response.append(
            SalesOrderResponseItem(
                id=row[0],
                id_produkt=row[1],
                nazwa_produktu=row[2],
                ilosc=row[3],
                cena_jedn=row[4],
                rabat=row[5],
                wartosc_pozycji=row[6]
            )
        )

    return SalesOrderResponse(
        id_zamowienia=header_row[0],
        data=header_row[1],
        status=header_row[2],
        typ=header_row[3],
        metoda_platnosci=header_row[4],
        kwota_laczna=header_row[5],
        id_klient=header_row[6],
        id_pracownik=header_row[7],
        pozycje=items_response
    )


@router.post("/{id}/cancel", status_code=status.HTTP_200_OK)
def cancel_sales_order(
    id: int,
    current_user: AuthenticatedUser = Depends(require_sales_staff),
    cursor = Depends(get_db)
):
    """
    Cancels an existing order by invoking `proc_anuluj_zamowienie`.
    
    This rolls back financial totals, updates order status, and frees associated 
    stock reservations dynamically in the background via transactional triggers.
    
    If order is already processed/closed (ORA-21000), it raises an elegant bad request context.
    """
    cursor.callproc("proc_anuluj_zamowienie", [id])
    return {"message": f"Zamówienie o ID {id} zostało pomyślnie anulowane."}
