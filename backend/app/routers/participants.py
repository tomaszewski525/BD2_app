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
from app.schemas.participants import (
    ParticipantCreate,
    ParticipantResponse,
    EnrollmentCreate,
    EnrollmentResponse,
    EnrollmentStatusUpdate,
    GroupParticipantInfo,
    ParticipantHistoryInfo,
)

router = APIRouter(prefix="/uczestnicy", tags=["uczestnicy"])

# Access authorization configuration matching the matrix in Section 4.5
# Obsługa uczestników: Sprzedawca (P), Magazynier (-), Koordynator (P), Administrator (P)
ALLOWED_ROLES = ["Sprzedawca", "Koordynator warsztatów", "Administrator"]
require_authorized_staff = RequireRole(ALLOWED_ROLES)


@router.post("", response_model=ParticipantResponse, status_code=status.HTTP_201_CREATED)
def register_participant(
    participant: ParticipantCreate,
    current_user: AuthenticatedUser = Depends(require_authorized_staff),
    cursor = Depends(get_db)
):
    """
    Registers a new participant in the database.
    
    If the participant is a minor (under 18), the database validation trigger
    `trg_UCZESTNIK_opiekun` is triggered. If the parent/guardian details are incomplete,
    database yields an ORA-20400 error which is elegantly parsed into an HTTP 422 error.
    """
    new_id_var = cursor.var(oracledb.NUMBER)
    
    cursor.execute(
        """
        INSERT INTO UCZESTNIK (
            imie, nazwisko, email, telefon, data_urodzenia, 
            imie_opiekuna, nazwisko_opiekuna, telefon_opiekuna
        )
        VALUES (:1, :2, :3, :4, :5, :6, :7, :8)
        RETURNING id INTO :9
        """,
        [
            participant.imie,
            participant.nazwisko,
            participant.email,
            participant.telefon,
            participant.data_urodzenia,
            participant.imie_opiekuna,
            participant.nazwisko_opiekuna,
            participant.telefon_opiekuna,
            new_id_var
        ]
    )
    
    new_id = int(new_id_var.getvalue()[0])
    
    return {
        "id": new_id,
        "imie": participant.imie,
        "nazwisko": participant.nazwisko,
        "email": participant.email,
        "telefon": participant.telefon,
        "data_urodzenia": participant.data_urodzenia,
        "imie_opiekuna": participant.imie_opiekuna,
        "nazwisko_opiekuna": participant.nazwisko_opiekuna,
        "telefon_opiekuna": participant.telefon_opiekuna
    }


@router.get("", response_model=List[ParticipantResponse])
def get_all_participants(
    current_user: AuthenticatedUser = Depends(require_authorized_staff),
    cursor = Depends(get_db)
):
    """
    Retrieves the list of all registered participants.
    """
    cursor.execute(
        """
        SELECT id, imie, nazwisko, email, telefon, data_urodzenia, 
               imie_opiekuna, nazwisko_opiekuna, telefon_opiekuna 
        FROM UCZESTNIK 
        ORDER BY id DESC
        """
    )
    rows = cursor.fetchall()
    results = []
    for r in rows:
        results.append({
            "id": r[0],
            "imie": r[1],
            "nazwisko": r[2],
            "email": r[3],
            "telefon": r[4],
            "data_urodzenia": str(r[5]) if r[5] is not None else None,
            "imie_opiekuna": r[6],
            "nazwisko_opiekuna": r[7],
            "telefon_opiekuna": r[8]
        })
    return results


@router.post("/zapis", response_model=EnrollmentResponse, status_code=status.HTTP_201_CREATED)
def enroll_participant_to_group(
    enrollment: EnrollmentCreate,
    current_user: AuthenticatedUser = Depends(require_authorized_staff),
    cursor = Depends(get_db)
):
    """
    Enrolls a participant in a specific workshop group.
    
    This endpoint DELEGATES logic entirely to the database and calls the stored procedure
    `proc_zapisz_uczestnika` in a transactional block. 
    It passes the ID of the logged-in employee (`current_user.id`) who processes the registration.
    
    Exceptions thrown by Oracle during the routine (like max seats limit ORA-20300 or
    duplicate enrollment ORA-20700) are caught and returned as HTTP 409 Conflict.
    """
    id_zapis_var = cursor.var(oracledb.NUMBER)
    
    # Execute database's transaction-heavy logic procedure
    cursor.callproc(
        "proc_zapisz_uczestnika",
        [
            enrollment.id_uczestnik,
            enrollment.id_grupa_zajeciowa,
            current_user.id,  # Servicing employee responsible for handling order creation
            enrollment.metoda_platnosci,
            id_zapis_var
        ]
    )
    
    new_zapis_id = int(id_zapis_var.getvalue())
    
    # Query back the newly generated enrollment record to serve as API response
    cursor.execute(
        """
        SELECT id, data_zapisu, status, id_grupa_zajeciowa, id_uczestnik, id_zamowienia, imie_uczestnika, nazwisko_uczestnika
        FROM ZAPIS_NA_GRUPE
        WHERE id = :1
        """,
        [new_zapis_id]
    )
    row = cursor.fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Błąd po operacji: Zapis został utworzony, ale nie odnaleziono rekordu w bazie."
        )
        
    return {
        "id": row[0],
        "data_zapisu": row[1],
        "status": row[2],
        "id_grupa_zajeciowa": row[3],
        "id_uczestnik": row[4],
        "id_zamowienia": row[5],
        "imie_uczestnika": row[6],
        "nazwisko_uczestnika": row[7]
    }


@router.put("/zapisy/{zapis_id}/status", status_code=status.HTTP_200_OK)
def update_enrollment_status(
    zapis_id: int,
    status_update: EnrollmentStatusUpdate,
    current_user: AuthenticatedUser = Depends(require_authorized_staff),
    cursor = Depends(get_db)
):
    """
    Alters the registration state of an enrollment (e.g. cancels it or marks it as completed).
    
    DB-side trigger `trg_ZAPIS_NA_GRUPE_licznik` automatically reacts on UPDATE to update or
    release the cached seat indicators (`GRUPA_ZAJECIOWA.liczba_zapisanych`) for the workspace.
    """
    cursor.execute(
        """
        UPDATE ZAPIS_NA_GRUPE
        SET status = :1
        WHERE id = :2
        """,
        [status_update.status, zapis_id]
    )
    
    if cursor.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nie odnaleziono zapisu o ID {zapis_id}."
        )
        
    return {"message": f"Status zapisu o ID {zapis_id} pomyślnie zaktualizowany na '{status_update.status}'."}


@router.get("/grupy/{grupa_id}", response_model=List[GroupParticipantInfo])
def get_group_participants(
    grupa_id: int,
    current_user: AuthenticatedUser = Depends(require_authorized_staff),
    cursor = Depends(get_db)
):
    """
    Returns the complete list of participants enrolled in the specified workshop group.
    Uses the redundant pre-joined historical values (imie_uczestnika and nazwisko_uczestnika)
    stored by the `trg_ZAPIS_NA_GRUPE_uczestnik` snapshot trigger.
    """
    cursor.execute(
        """
        SELECT id, id_uczestnik, imie_uczestnika, nazwisko_uczestnika, data_zapisu, status
        FROM ZAPIS_NA_GRUPE
        WHERE id_grupa_zajeciowa = :1
        ORDER BY nazwisko_uczestnika, imie_uczestnika
        """,
        [grupa_id]
    )
    rows = cursor.fetchall()
    
    result = []
    for row in rows:
        result.append({
            "id_zapis": row[0],
            "id_uczestnik": row[1],
            "imie_uczestnika": row[2],
            "nazwisko_uczestnika": row[3],
            "data_zapisu": row[4],
            "status_zapisu": row[5]
        })
        
    return result


@router.get("/{uczestnik_id}/zapisy", response_model=List[ParticipantHistoryInfo])
def get_participant_enrollment_history(
    uczestnik_id: int,
    current_user: AuthenticatedUser = Depends(require_authorized_staff),
    cursor = Depends(get_db)
):
    """
    Lists the chronological history of workshop enrollments, along with 
    associated details of physical class groups and standard definition models.
    """
    cursor.execute(
        """
        SELECT z.id, z.data_zapisu, z.status, g.id, g.nazwa, w.id, w.nazwa
        FROM ZAPIS_NA_GRUPE z
        JOIN GRUPA_ZAJECIOWA g ON z.id_grupa_zajeciowa = g.id
        JOIN CYKL_WARSZTATOW c ON g.id_cykl_warsztatow = c.id
        JOIN WARSZTAT w ON c.id_warsztat = w.id
        WHERE z.id_uczestnik = :1
        ORDER BY z.data_zapisu DESC
        """,
        [uczestnik_id]
    )
    rows = cursor.fetchall()
    
    result = []
    for row in rows:
        result.append({
            "id_zapis": row[0],
            "data_zapisu": row[1],
            "status_zapisu": row[2],
            "id_grupa": row[3],
            "nazwa_grupy": row[4],
            "id_warsztatu": row[5],
            "nazwa_warsztatu": row[6]
        })
        
    return result
