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
from app.schemas.workshops import (
    WorkshopCreate,
    WorkshopResponse,
    WorkshopCycleCreate,
    WorkshopCycleResponse,
    WorkshopEditionCreate,
    WorkshopEditionResponse,
    WorkshopGroupCreate,
    WorkshopGroupResponse,
)

router = APIRouter(prefix="/workshops", tags=["warsztaty"])

# Access authorization configuration matching section 4.5 & assignment prompt
# Warsztaty: Sprzedawca (O), Magazynier (O), Koordynator (P), Administrator (P)
WRITE_ROLES = ["Koordynator warsztatów", "Administrator"]
READ_ROLES = ["Sprzedawca", "Magazynier", "Koordynator warsztatów", "Administrator"]

require_write_access = RequireRole(WRITE_ROLES)
require_read_access = RequireRole(READ_ROLES)


# --- 1. DEFINICJE WARSZTATÓW ---

@router.get("", response_model=List[WorkshopResponse])
def get_workshops(
    current_user: AuthenticatedUser = Depends(require_read_access),
    cursor = Depends(get_db)
):
    """
    Lists all planned or active workshop structures in the store.
    """
    cursor.execute(
        """
        SELECT id, nazwa, opis, poziom_trudnosci, czas_trwania_min, max_uczestnikow, cena_uczestnika
        FROM WARSZTAT
        ORDER BY nazwa
        """
    )
    rows = cursor.fetchall()
    
    workshops = []
    for r in rows:
        workshops.append(
            WorkshopResponse(
                id=r[0],
                nazwa=r[1],
                opis=r[2],
                poziom_trudnosci=r[3],
                czas_trwania_min=r[4],
                max_uczestnikow=r[5],
                cena_uczestnika=r[6]
            )
        )
    return workshops


@router.post("", response_model=WorkshopResponse, status_code=status.HTTP_201_CREATED)
def create_workshop(
    workshop: WorkshopCreate,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Creates a new high-level workshop definition plan.
    """
    new_id_var = cursor.var(oracledb.NUMBER)
    cursor.execute(
        """
        INSERT INTO WARSZTAT (nazwa, opis, poziom_trudnosci, czas_trwania_min, max_uczestnikow, cena_uczestnika)
        VALUES (:1, :2, :3, :4, :5, :6)
        RETURNING id INTO :7
        """,
        [
            workshop.nazwa,
            workshop.opis,
            workshop.poziom_trudnosci,
            workshop.czas_trwania_min,
            workshop.max_uczestnikow,
            float(workshop.cena_uczestnika),
            new_id_var
        ]
    )
    new_id = int(new_id_var.getvalue()[0])
    return {**workshop.dict(), "id": new_id}


# --- 2. CYKLE WARSZTATOWE ---

@router.get("/cycles", response_model=List[WorkshopCycleResponse])
def get_workshop_cycles(
    current_user: AuthenticatedUser = Depends(require_read_access),
    cursor = Depends(get_db)
):
    """
    Lists scheduled series/cycles of workshops.
    """
    cursor.execute(
        """
        SELECT id, czestotliwosc, data_rozpoczecia, data_zakonczenia, dzien_tygodnia, id_warsztat
        FROM CYKL_WARSZTATOW
        ORDER BY data_rozpoczecia DESC
        """
    )
    rows = cursor.fetchall()
    
    cycles = []
    for r in rows:
        cycles.append(
            WorkshopCycleResponse(
                id=r[0],
                czestotliwosc=r[1],
                data_rozpoczecia=r[2],
                data_zakonczenia=r[3],
                dzien_tygodnia=r[4],
                id_warsztat=r[5]
            )
        )
    return cycles


@router.post("/cycles", response_model=WorkshopCycleResponse, status_code=status.HTTP_201_CREATED)
def create_workshop_cycle(
    cycle: WorkshopCycleCreate,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Schedules a recurrent sequence cycle of classes for a specific workshop.
    """
    new_id_var = cursor.var(oracledb.NUMBER)
    cursor.execute(
        """
        INSERT INTO CYKL_WARSZTATOW (czestotliwosc, data_rozpoczecia, data_zakonczenia, dzien_tygodnia, id_warsztat)
        VALUES (:1, :2, :3, :4, :5)
        RETURNING id INTO :6
        """,
        [
            cycle.czestotliwosc,
            cycle.data_rozpoczecia,
            cycle.data_zakonczenia,
            cycle.dzien_tygodnia,
            cycle.id_warsztat,
            new_id_var
        ]
    )
    new_id = int(new_id_var.getvalue()[0])
    return {**cycle.dict(), "id": new_id}


# --- 3. EDYCJE WARSZTATOWE (Single Events) ---

@router.get("/editions", response_model=List[WorkshopEditionResponse])
def get_workshop_editions(
    current_user: AuthenticatedUser = Depends(require_read_access),
    cursor = Depends(get_db)
):
    """
    Retrieves individual scheduled meetings/sessions.
    """
    cursor.execute(
        """
        SELECT id, numer_zajec, status, id_cykl_warsztatow, id_warsztat
        FROM EDYCJA_WARSZTATU
        ORDER BY id_cykl_warsztatow, numer_zajec
        """
    )
    rows = cursor.fetchall()
    
    editions = []
    for r in rows:
        editions.append(
            WorkshopEditionResponse(
                id=r[0],
                numer_zajec=r[1],
                status=r[2],
                id_cykl_warsztatow=r[3],
                id_warsztat=r[4]
            )
        )
    return editions


@router.post("/editions", response_model=WorkshopEditionResponse, status_code=status.HTTP_201_CREATED)
def create_workshop_edition(
    edition: WorkshopEditionCreate,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Schedules an individual single session meeting within an established cycle.
    
    The redundant key `id_warsztat` is populated on BEFORE INSERT by the database 
    trigger `trg_EDYCJA_WARSZTATU_warsztat`.
    """
    new_id_var = cursor.var(oracledb.NUMBER)
    cursor.execute(
        """
        INSERT INTO EDYCJA_WARSZTATU (numer_zajec, status, id_cykl_warsztatow)
        VALUES (:1, :2, :3)
        RETURNING id INTO :4
        """,
        [
            edition.numer_zajec,
            edition.status,
            edition.id_cykl_warsztatow,
            new_id_var
        ]
    )
    new_id = int(new_id_var.getvalue()[0])
    
    # Fetch back the newly created entry to read the pre-joined redundant FK id_warsztat set by trigger
    cursor.execute(
        "SELECT id_warsztat FROM EDYCJA_WARSZTATU WHERE id = :1",
        [new_id]
    )
    resolved_fk = cursor.fetchone()[0]
    
    return {
        "id": new_id,
        "numer_zajec": edition.numer_zajec,
        "status": edition.status,
        "id_cykl_warsztatow": edition.id_cykl_warsztatow,
        "id_warsztat": resolved_fk
    }


# --- KRYTYCZNE: MATERIAL RESERVATION & EVENT COMPLETION PROCEDURES ---

@router.post("/editions/{id}/reserve_materials", status_code=status.HTTP_200_OK)
def reserve_materials_for_edition(
    id: int,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Invokes the PL/SQL database storage routine `proc_zarezerwuj_materialy` to verify on-hand 
    components and securely block them for this workshop meeting.
    
    If raw product resources are insufficient during transaction steps, database raises ORA-20900
    which is handled gracefully and returned to API client with 409 Conflict.
    """
    # Simply delegate process entirely to the PL/SQL service routine
    cursor.callproc("proc_zarezerwuj_materialy", [id])
    return {"message": f"Pomyślnie zarezerwowano komponenty i materiały dla edycji warsztatu o ID {id}."}


@router.post("/editions/{id}/finish", status_code=status.HTTP_200_OK)
def finish_workshop_edition(
    id: int,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Concludes an active workshop meeting session by invoking `proc_zakoncz_edycje`.
    
    This transactional call changes status, releases reservation thresholds, and records actual 
    material counts consumed.
    
    If the current status of the target session does not allow completion, Oracle raises ORA-21100,
    which is returned as 409 Conflict.
    """
    cursor.callproc("proc_zakoncz_edycje", [id])
    return {"message": f"Pomyślnie zakończono edycję warsztatu o ID {id}. Stany rezerwacyjne zostały zwolnione."}


# --- 4. GRUPY ZAJĘCIOWE ---

@router.get("/groups", response_model=List[WorkshopGroupResponse])
def get_workshop_groups(
    current_user: AuthenticatedUser = Depends(require_read_access),
    cursor = Depends(get_db)
):
    """
    Lists physical student project groups assigned to cycles.
    """
    cursor.execute(
        """
        SELECT id, nazwa, id_cykl_warsztatow, id_opiekun, liczba_zapisanych
        FROM GRUPA_ZAJECIOWA
        ORDER BY nazwa
        """
    )
    rows = cursor.fetchall()
    
    groups = []
    for r in rows:
        groups.append(
            WorkshopGroupResponse(
                id=r[0],
                nazwa=r[1],
                id_cykl_warsztatow=r[2],
                id_opiekun=r[3],
                liczba_zapisanych=r[4]
            )
        )
    return groups


@router.post("/groups", response_model=WorkshopGroupResponse, status_code=status.HTTP_201_CREATED)
def create_workshop_group(
    group: WorkshopGroupCreate,
    current_user: AuthenticatedUser = Depends(require_write_access),
    cursor = Depends(get_db)
):
    """
    Creates a new physical learning group for a workshop cycle.
    """
    new_id_var = cursor.var(oracledb.NUMBER)
    cursor.execute(
        """
        INSERT INTO GRUPA_ZAJECIOWA (nazwa, id_cykl_warsztatow, id_opiekun, liczba_zapisanych)
        VALUES (:1, :2, :3, 0)
        RETURNING id INTO :4
        """,
        [
            group.nazwa,
            group.id_cykl_warsztatow,
            group.id_opiekun,
            new_id_var
        ]
    )
    new_id = int(new_id_var.getvalue()[0])
    return {
        "id": new_id,
        "nazwa": group.nazwa,
        "id_cykl_warsztatow": group.id_cykl_warsztatow,
        "id_opiekun": group.id_opiekun,
        "liczba_zapisanych": 0
    }
