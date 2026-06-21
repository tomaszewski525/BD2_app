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
from app.schemas.hr import (
    EmployeeCreate,
    EmployeeResponse,
    InstructorCreate,
    InstructorResponse,
    InstructorUpdate,
)

router = APIRouter(prefix="/hr", tags=["kadry i opiekunowie"])

# Access authorization configuration matching matrix section 4.5
# Kadry i opiekunowie: Sprzedawca (-), Magazynier (-), Koordynator (E), Administrator (P)
require_admin_access = RequireRole(["Administrator"])
require_coordinator_or_admin = RequireRole(["Koordynator warsztatów", "Administrator"])


# --- 1. PRACOWNICY (Administratorzy tylko) ---

@router.get("/employees", response_model=List[EmployeeResponse])
def get_employees(
    current_user: AuthenticatedUser = Depends(require_admin_access),
    cursor = Depends(get_db)
):
    """
    Lists all store and workshop staff employees. 
    Accessible ONLY to Administrator.
    """
    cursor.execute(
        """
        SELECT id, imie, nazwisko, stanowisko, data_zatrudnienia, telefon, email, id_przelozony
        FROM PRACOWNIK
        ORDER BY nazwisko, imie
        """
    )
    rows = cursor.fetchall()
    
    employees = []
    for r in rows:
        employees.append(
            EmployeeResponse(
                id=r[0],
                imie=r[1],
                nazwisko=r[2],
                stanowisko=r[3],
                data_zatrudnienia=r[4],
                telefon=r[5],
                email=r[6],
                id_przelozony=r[7]
            )
        )
    return employees


@router.post("/employees", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
def create_employee(
    emp: EmployeeCreate,
    current_user: AuthenticatedUser = Depends(require_admin_access),
    cursor = Depends(get_db)
):
    """
    Registers a new employee context entry in database.
    Accessible ONLY to Administrator.
    """
    new_id_var = cursor.var(oracledb.NUMBER)
    cursor.execute(
        """
        INSERT INTO PRACOWNIK (imie, nazwisko, stanowisko, data_zatrudnienia, telefon, email, id_przelozony)
        VALUES (:1, :2, :3, :4, :5, :6, :7)
        RETURNING id INTO :8
        """,
        [
            emp.imie,
            emp.nazwisko,
            emp.stanowisko,
            emp.data_zatrudnienia,
            emp.telefon,
            emp.email,
            emp.id_przelozony,
            new_id_var
        ]
    )
    new_id = int(new_id_var.getvalue()[0])
    return {**emp.dict(), "id": new_id}


# --- 2. OPIEKUNOWIE WARSZTATÓW (Administratorzy i Koordynatorzy) ---

@router.get("/instructors", response_model=List[InstructorResponse])
def get_instructors(
    current_user: AuthenticatedUser = Depends(require_coordinator_or_admin),
    cursor = Depends(get_db)
):
    """
    Lists active workshop session instructors and qualifying descriptions.
    Accessible to: Administrator and Koordynator warsztatów.
    """
    cursor.execute(
        """
        SELECT id, imie, nazwisko, email, telefon, kwalifikacje, id_pracownik
        FROM OPIEKUN
        ORDER BY nazwisko, imie
        """
    )
    rows = cursor.fetchall()
    
    instructors = []
    for r in rows:
        instructors.append(
            InstructorResponse(
                id=r[0],
                imie=r[1],
                nazwisko=r[2],
                email=r[3],
                telefon=r[4],
                kwalifikacje=r[5],
                id_pracownik=r[6]
            )
        )
    return instructors


@router.post("/instructors", response_model=InstructorResponse, status_code=status.HTTP_201_CREATED)
def create_instructor(
    inst: InstructorCreate,
    current_user: AuthenticatedUser = Depends(require_coordinator_or_admin),
    cursor = Depends(get_db)
):
    """
    Creates a new workshop instructor entry. 
    Accessible to: Administrator and Koordynator warsztatów.
    """
    new_id_var = cursor.var(oracledb.NUMBER)
    cursor.execute(
        """
        INSERT INTO OPIEKUN (imie, nazwisko, email, telefon, kwalifikacje, id_pracownik)
        VALUES (:1, :2, :3, :4, :5, :6)
        RETURNING id INTO :7
        """,
        [
            inst.imie,
            inst.nazwisko,
            inst.email,
            inst.telefon,
            inst.kwalifikacje,
            inst.id_pracownik,
            new_id_var
        ]
    )
    new_id = int(new_id_var.getvalue()[0])
    return {**inst.dict(), "id": new_id}


@router.put("/instructors/{id}", response_model=InstructorResponse, status_code=status.HTTP_200_OK)
def update_instructor(
    id: int,
    inst_update: InstructorUpdate,
    current_user: AuthenticatedUser = Depends(require_coordinator_or_admin),
    cursor = Depends(get_db)
):
    """
    Edits qualifications, references, or contact info of an active workshop instructor.
    Fulfills the prompt matrix requirement: 'Koordynator może mieć ograniczony dostęp tylko do edycji danych opiekunów'.
    """
    # Verify if instructor exists first
    cursor.execute("SELECT id FROM OPIEKUN WHERE id = :1", [id])
    row = cursor.fetchone()
    if not row:
         raise HTTPException(
             status_code=status.HTTP_404_NOT_FOUND,
             detail=f"Nie odnaleziono opiekuna/instruktora o ID {id}."
         )
         
    # Build dynamic update statement based on provided values
    update_fields = []
    params = []
    
    for field, value in inst_update.dict(exclude_unset=True).items():
        update_fields.append(f"{field} = :{len(params) + 1}")
        params.append(value)
        
    if not update_fields:
         raise HTTPException(
             status_code=status.HTTP_400_BAD_REQUEST,
             detail="Nie podano żadnych pól do aktualizacji."
         )
         
    params.append(id)
    sql = f"UPDATE OPIEKUN SET {', '.join(update_fields)} WHERE id = :{len(params)}"
    cursor.execute(sql, params)
    
    # Query back updated instructor row
    cursor.execute(
        """
        SELECT id, imie, nazwisko, email, telefon, kwalifikacje, id_pracownik
        FROM OPIEKUN
        WHERE id = :1
        """,
        [id]
    )
    updated = cursor.fetchone()
    
    return InstructorResponse(
        id=updated[0],
        imie=updated[1],
        nazwisko=updated[2],
        email=updated[3],
        telefon=updated[4],
        kwalifikacje=updated[5],
        id_pracownik=updated[6]
    )
