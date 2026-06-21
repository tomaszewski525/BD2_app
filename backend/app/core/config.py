import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings

# Wczytuje zmienne z pliku .env do os.environ, zanim ponizsze os.getenv(...)
# je odczyta. Bez tego wywolania plik .env byl calkowicie ignorowany, a aplikacja
# zawsze startowala z wartosciami domyslnymi (SIMULATE_DB=true, DB_DSN=ORCL),
# niezaleznie od tego, co faktycznie wpisano w .env.
load_dotenv()


class Settings(BaseSettings):
    # API configuration
    API_V1_STR: str = "/api"
    PROJECT_NAME: str = "Sklep Malarski & Warsztaty API"

    # Oracle Database configuration
    DB_USER: str = os.getenv("DB_USER", "oracle_user")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "oracle_password")
    DB_DSN: str = os.getenv("DB_DSN", "localhost:1521/ORCL")
    SIMULATE_DB: bool = os.getenv("SIMULATE_DB", "true").lower() in ("true", "1", "yes")

    # JWT Authentication configuration
    JWT_SECRET: str = os.getenv("JWT_SECRET", "super_secret_key_change_me_in_production")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hours session duration

    class Config:
        case_sensitive = True


settings = Settings()