from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging

from app.core.config import settings
from app.database.connection import get_db_pool, close_db_pool
from app import auth
from app.routers import participants, sales, deliveries, workshops, warehouse, assortment, hr, reports

# Set up logging format
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("app.main")

# Initialize FastAPI App
app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "Szkielet API dla sklepu z artykułami malarskimi i warsztatów. "
        "Architektura bazuje na pełnej delegacji reguł spójności, agregacji oraz "
        "logiki transakcyjnej bezpośrednio do procedur składowanych bazy Oracle (PL/SQL)."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Set up CORS middleware for integration with the React/Vite/TypeScript frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Set to specific origins in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event():
    """
    Triggers on application start. Establishes the connection pool to the Oracle database.
    """
    logger.info("Starting up FastAPI application...")
    try:
        # Pre-initialize database pool
        get_db_pool()
        logger.info("Application startup completed successfully.")
    except Exception as e:
        logger.error(f"Error during application pools initialization: {e}")


@app.on_event("shutdown")
def shutdown_event():
    """
    Triggers on application shutdown. Securely closes connections in the pool to release resources.
    """
    logger.info("Shutting down FastAPI application...")
    close_db_pool()
    logger.info("Application shutdown completed.")


# Include routers under the standard API prefix specified in core config
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(participants.router, prefix=settings.API_V1_STR)
app.include_router(sales.router, prefix=settings.API_V1_STR)
app.include_router(deliveries.router, prefix=settings.API_V1_STR)
app.include_router(workshops.router, prefix=settings.API_V1_STR)
app.include_router(warehouse.router, prefix=settings.API_V1_STR)
app.include_router(assortment.router, prefix=settings.API_V1_STR)
app.include_router(hr.router, prefix=settings.API_V1_STR)
app.include_router(reports.router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Wprowadzenie"])
def read_root():
    """
    Public landing page returning API information and a brief architectural roadmap.
    """
    return {
        "status": "online",
        "system": settings.PROJECT_NAME,
        "message": "Witamy w backendzie sklepu malarskiego i warsztatów artystycznych.",
        "architektura": "Baza Danych Oracle (oracledb) z logiką zapakowaną w procedury składowane PL/SQL.",
        "dokumentacja_api": "/docs"
    }


@app.get("/health", tags=["Wprowadzenie"])
def health_check():
    """
    Health check API endpoint verifying service responsiveness.
    """
    return {"status": "healthy"}
