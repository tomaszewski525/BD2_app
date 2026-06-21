from typing import List, Optional
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel

try:
    import oracledb
except ImportError:
    class _OracleFallback:
        NUMBER = object
        DatabaseError = Exception

    oracledb = _OracleFallback()

from app.core import security
from app.core.config import settings
from app.database.connection import db_session
from app.schemas.auth import Token, TokenData, UserLogin, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# Defined roles supported by the system configuration
VALID_ROLES = ["Sprzedawca", "Magazynier", "Koordynator warsztatów", "Administrator"]


class AuthenticatedUser(BaseModel):
    id: int
    email: str
    imie: str
    nazwisko: str
    stanowisko: str
    role: str


def map_stanowisko_to_role(stanowisko: str) -> str:
    """
    Maps positions from the PRACOWNIK table to one of the four key system roles.
    """
    stanowisko_lower = stanowisko.lower()
    if "admin" in stanowisko_lower or "kierownik" in stanowisko_lower or "dyrektor" in stanowisko_lower:
        return "Administrator"
    elif "magazyn" in stanowisko_lower or "magazynier" in stanowisko_lower:
        return "Magazynier"
    elif "koordynator" in stanowisko_lower or "warsztat" in stanowisko_lower:
        return "Koordynator warsztatów"
    else:
        return "Sprzedawca"  # Default fallback role matching most employees


@router.post("/login", response_model=Token)
def login_for_access_token(login_data: UserLogin):
    """
    Authenticates employees by verifying their professional email against the PRACOWNIK table.
    For demonstration and integration simplicity, we allow valid employee emails to access the skeleton.
    In production, a custom PASSWORD or HASLO column can be added to the PRACOWNIK table for strict auditing.
    """
    with db_session() as cursor:
        cursor.execute(
            """
            SELECT id, email, imie, nazwisko, stanowisko 
            FROM PRACOWNIK 
            WHERE email = :1
            """,
            [login_data.username.strip()]
        )
        row = cursor.fetchone()

        if not row:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Niepoprawny login (adres e-mail) pracownika.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        emp_id, email, imie, nazwisko, stanowisko = row
        assigned_role = map_stanowisko_to_role(stanowisko)

        # Generate access token
        access_token = security.create_access_token(
            subject=str(emp_id),
            role=assigned_role
        )

        return {"access_token": access_token, "token_type": "bearer"}


def get_current_user(token: str = Depends(oauth2_scheme)) -> AuthenticatedUser:
    """
    Dependency that decodes and validates JWT token, verifies that the employee exists 
    in the database, and returns their populated model.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Nie można zweryfikować poświadczeń użytkownika.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        emp_id_str: str = payload.get("sub")
        role_claim: str = payload.get("role")
        if emp_id_str is None:
            raise credentials_exception
        token_data = TokenData(username=emp_id_str, role=role_claim)
    except jwt.PyJWTError:
        raise credentials_exception

    with db_session() as cursor:
        cursor.execute(
            """
            SELECT id, email, imie, nazwisko, stanowisko 
            FROM PRACOWNIK 
            WHERE id = :1
            """,
            [int(token_data.username)]
        )
        row = cursor.fetchone()

        if not row:
            raise credentials_exception

        emp_id, email, imie, nazwisko, stanowisko = row
        user_role = map_stanowisko_to_role(stanowisko)

        # Double check if token role wasn't modified after token issue
        if user_role != token_data.role:
            logger.warning(f"Role mismatch detected for employee {emp_id}: Token role={token_data.role}, DB role={user_role}")

        return AuthenticatedUser(
            id=emp_id,
            email=email,
            imie=imie,
            nazwisko=nazwisko,
            stanowisko=stanowisko,
            role=user_role
        )


@router.get("/me", response_model=AuthenticatedUser)
def get_user_me(current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Returns the authenticated employee's profile info.
    """
    return current_user


class RequireRole:
    """
    FastAPI dependency factory class enforcing role-based security policies for endpoints.
    Allows only employees belonging to the specified allowed roles.
    """
    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: AuthenticatedUser = Depends(get_current_user)):
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Brak uprawnień. Dostęp do tego zasobu wymaga jednej z ról: {', '.join(self.allowed_roles)}. Twoja rola: {current_user.role}"
            )
        return current_user
